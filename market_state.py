# -*- coding: utf-8 -*-
"""
A股市场状态分析器
=================
不预测涨跌，只回答一个可统计的问题：
「历史上出现和今天相似的状态后，未来 20/60/120/250 个交易日实际发生了什么？」

状态由 2 个维度定义：
  1. 回撤深度  —— 相对过去 250 日最高点的跌幅
  2. 波动水平  —— 20 日已实现波动率在过去 3 年中的分位

输出：每个指数在每种历史状态下的未来收益分布（胜率 / 中位数 / 最好 / 最差）
"""
import sys, io, os, json, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
import numpy as np
import pandas as pd
import akshare as ak

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data")
os.makedirs(OUT, exist_ok=True)

INDICES = [
    ("sh000300", "沪深300"),
    ("sh000905", "中证500"),
    ("sh000852", "中证1000"),
    ("sh000016", "上证50"),
    ("sz399006", "创业板指"),
    ("sh000688", "科创50"),
]

HORIZONS = [20, 60, 120, 250]   # 交易日


def load_index(code: str) -> pd.DataFrame:
    df = ak.index_zh_daily_sina(symbol=code)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)
    for c in ("open", "high", "low", "close", "volume"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df.dropna(subset=["close"])


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    c = d["close"]
    # 回撤：相对过去 250 日最高（含当日）
    roll_max = c.rolling(250, min_periods=60).max()
    d["drawdown"] = c / roll_max - 1.0
    # 20 日已实现波动率（年化）
    logret = np.log(c / c.shift(1))
    d["vol20"] = logret.rolling(20).std() * np.sqrt(252)
    # 波动率在过去 3 年（750 交易日）中的分位
    d["vol_pct"] = d["vol20"].rolling(750, min_periods=250).rank(pct=True)
    # 量能：20 日均量 / 250 日均量
    d["vol_ratio"] = d["volume"].rolling(20).mean() / d["volume"].rolling(250).mean()
    # 未来收益
    for h in HORIZONS:
        d[f"fwd{h}"] = c.shift(-h) / c - 1.0
    return d


def dd_bucket(x: float) -> str:
    if pd.isna(x):
        return "NA"
    if x > -0.05:
        return "A 接近新高(>-5%)"
    if x > -0.15:
        return "B 浅回撤(-5~-15%)"
    if x > -0.25:
        return "C 中回撤(-15~-25%)"
    if x > -0.40:
        return "D 深回撤(-25~-40%)"
    return "E 极深(<-40%)"


def vol_bucket(x: float) -> str:
    if pd.isna(x):
        return "NA"
    if x < 0.33:
        return "低波"
    if x < 0.67:
        return "中波"
    return "高波"


def analyse(code: str, name: str) -> dict:
    df = load_index(code)
    d = build_features(df)
    last = d.iloc[-1]

    res = {
        "code": code,
        "name": name,
        "last_date": str(last["date"].date()),
        "close": round(float(last["close"]), 2),
        "drawdown": round(float(last["drawdown"]) * 100, 2),
        "vol20_annual": round(float(last["vol20"]) * 100, 2),
        "vol_pct": None if pd.isna(last["vol_pct"]) else round(float(last["vol_pct"]) * 100, 1),
        "volume_ratio": None if pd.isna(last["vol_ratio"]) else round(float(last["vol_ratio"]), 2),
        # 点位历史分位（全样本 / 近10年）
        "px_pct_all": round(float((d["close"] <= last["close"]).mean()) * 100, 1),
        "px_pct_10y": round(float((d.loc[d["date"] >= last["date"] - pd.Timedelta(days=3650), "close"] <= last["close"]).mean()) * 100, 1),
        "hist_start": str(d["date"].iloc[0].date()),
        "n_days": len(d),
        "state": f"{dd_bucket(last['drawdown'])} × {vol_bucket(last['vol_pct'])}",
        "horizons": {},
    }

    # 条件收益：同一 回撤档 × 波动档 下的历史未来收益
    d["dd_b"] = d["drawdown"].map(dd_bucket)
    d["vol_b"] = d["vol_pct"].map(vol_bucket)
    same = d[(d["dd_b"] == res["state"].split(" × ")[0]) & (d["vol_b"] == res["state"].split(" × ")[1])]
    for h in HORIZONS:
        s = same[f"fwd{h}"].dropna()
        if len(s) < 5:
            res["horizons"][h] = {"n": int(len(s))}
            continue
        res["horizons"][h] = {
            "n": int(len(s)),
            "winrate": round(float((s > 0).mean()) * 100, 1),
            "median": round(float(s.median()) * 100, 2),
            "mean": round(float(s.mean()) * 100, 2),
            "p10": round(float(s.quantile(0.10)) * 100, 2),
            "p90": round(float(s.quantile(0.90)) * 100, 2),
            "worst": round(float(s.min()) * 100, 2),
            "best": round(float(s.max()) * 100, 2),
        }

    # 全样本基准（不区分状态），用于对比"今天的状态是否比平均水平更好"
    res["baseline"] = {}
    for h in HORIZONS:
        s = d[f"fwd{h}"].dropna()
        res["baseline"][h] = {
            "winrate": round(float((s > 0).mean()) * 100, 1),
            "median": round(float(s.median()) * 100, 2),
        }
    return res


def main():
    t0 = time.time()
    out = []
    for code, name in INDICES:
        try:
            r = analyse(code, name)
            out.append(r)
            print(f"[OK] {name:8s} {r['close']:>10.2f}  回撤{r['drawdown']:>7.2f}%  "
                  f"波动{r['vol20_annual']:>5.2f}%(分位{r['vol_pct']}%)  状态={r['state']}")
        except Exception as e:
            print(f"[FAIL] {name}: {type(e).__name__}: {e}")

    payload = {"generated": time.strftime("%Y-%m-%d %H:%M:%S"), "indices": out}
    out_path = os.path.join(OUT, "latest.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"\n耗时 {time.time()-t0:.1f}s → data/latest.json")

    # 可选：写进 Supabase（没配凭据就跳过）
    try:
        import db
        db.upload(out)
    except Exception as e:
        print(f"[db] 跳过: {type(e).__name__}: {e}")

    # 结构化明细
    for r in out:
        print(f"\n{'='*66}\n{r['name']} ({r['last_date']})  收盘 {r['close']}")
        print(f"  历史区间 {r['hist_start']} 起，共 {r['n_days']} 个交易日")
        print(f"  当前回撤 {r['drawdown']}%   20日年化波动 {r['vol20_annual']}% (3年分位 {r['vol_pct']}%)   量能比 {r['volume_ratio']}")
        print(f"  点位分位：全样本 {r['px_pct_all']}% / 近10年 {r['px_pct_10y']}%")
        print(f"  当前状态：{r['state']}   历史同状态样本 n={r['horizons'][HORIZONS[0]].get('n','-')}")
        print(f"  {'持有期':<8}{'样本':>6}{'胜率':>8}{'中位数':>9}{'10分位':>9}{'90分位':>9}{'最差':>9}")
        for h in HORIZONS:
            x = r["horizons"][h]
            if "winrate" not in x:
                continue
            print(f"  {str(h)+'日':<8}{x['n']:>6}{x['winrate']:>7.1f}%{x['median']:>8.2f}%"
                  f"{x['p10']:>8.2f}%{x['p90']:>8.2f}%{x['worst']:>8.2f}%")
        b = r["baseline"]
        print(f"  基线(全历史)：", end="")
        print("  ".join(f"{h}日 胜率{b[h]['winrate']}%/中位{b[h]['median']}%" for h in HORIZONS))


if __name__ == "__main__":
    main()
