# -*- coding: utf-8 -*-
"""从 market_state.json 生成 HTML 研报"""
import json, os, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
data = json.load(open(os.path.join(HERE, "data", "latest.json"), encoding="utf-8"))
IDX = data["indices"]
LAST = IDX[0]["last_date"] if IDX else ""


def pick(part):
    """按名字片段取指数记录"""
    for r in IDX:
        if part in r["name"]:
            return r
    return None


SH50, CYB, KC = pick("上证50"), pick("创业板"), pick("科创50")
KC_N = ((KC["horizons"].get("250", {}) or {}).get("n") if KC else None) or 0
# 样本起点差：用实际起始年份算，不写死
_years = {}
for _r in IDX:
    try:
        _years[_r["name"]] = int(str(_r["hist_start"])[:4])
    except Exception:
        pass
SPAN = (max(_years.values()) - min(_years.values())) if _years else 0
SPAN_OLDEST = min(_years, key=_years.get) if _years else ""
SPAN_NEWEST = max(_years, key=_years.get) if _years else ""

def cls(v):
    return "up" if v > 0 else ("down" if v < 0 else "flat")

def pct(v, d=2):
    if v is None: return "—"
    return f"{v:+.{d}f}%"

def dd_color(v):
    return "#27ae60" if v < 0 else "#c0392b"

def sample_badge(n):
    if n is None: return ("样本不足", "#999")
    if n < 30: return (f"n={n} 噪音", "#c0392b")
    if n < 80: return (f"n={n} 偏弱", "#d68910")
    return (f"n={n} 可用", "#27ae60")

# ── 状态卡片 ──────────────────────────────────────────────
cards = []
for r in IDX:
    hs = r["horizons"]
    h250 = hs.get("250", {})
    n250 = h250.get("n")
    badge, bcolor = sample_badge(n250)
    wr = h250.get("winrate")
    md = h250.get("median")
    cards.append(f"""
    <div class="card">
      <div class="card-h">
        <span class="nm">{r['name']}</span>
        <span class="cd">{r['code']}</span>
      </div>
      <div class="big">{r['close']:.2f}</div>
      <div class="sub">回撤 <b style="color:{dd_color(r['drawdown'])}">{r['drawdown']:+.2f}%</b>
        · 波动分位 <b>{r['vol_pct']}%</b></div>
      <div class="bar-wrap"><div class="bar" style="width:{min(r['px_pct_all'],100)}%;background:#2c3e50"></div></div>
      <div class="sub2">点位分位 全样本 {r['px_pct_all']}% / 近10年 {r['px_pct_10y']}%</div>
      <div class="state">{r['state']}</div>
      <div class="fwd">
        <span class="fl">250日后</span>
        <span class="fv {'up' if (wr or 0)>=50 else 'down'}">胜率 {wr if wr is not None else '—'}%</span>
        <span class="fv {'up' if (md or 0)>=0 else 'down'}">中位 {pct(md)}</span>
      </div>
      <div class="badge" style="border-color:{bcolor};color:{bcolor}">{badge}</div>
    </div>""")

# ── 条件收益表 ────────────────────────────────────────────
rows = []
for r in IDX:
    cells = []
    for h in [20, 60, 120, 250]:
        x = r["horizons"].get(str(h), {})
        if "winrate" not in x:
            cells.append('<td class="na">样本不足</td>'); continue
        wr = x["winrate"]; md = x["median"]; n = x["n"]
        c = "up" if md >= 0 else "down"
        dim = ' style="opacity:.45"' if n < 30 else ""
        cells.append(f'<td{dim}><span class="cell-w">{wr:.0f}%</span>'
                     f'<span class="cell-m {c}">{md:+.1f}%</span>'
                     f'<span class="cell-n">n={n}</span></td>')
    rows.append(f"<tr><th>{r['name']}<span class='th-s'>{r['state']}</span></th>{''.join(cells)}</tr>")

# ── 基线对比表 ────────────────────────────────────────────
brows = []
for r in IDX:
    b = r["baseline"]
    cells = []
    for h in [20, 60, 120, 250]:
        x = b.get(str(h), {})
        cells.append(f'<td><span class="cell-w">{x.get("winrate","—")}%</span>'
                     f'<span class="cell-m flat">{x.get("median","—"):+.2f}%</span></td>'
                     if isinstance(x.get("median"), (int, float)) else "<td>—</td>")
    brows.append(f"<tr><th>{r['name']}</th>{''.join(cells)}</tr>")

html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>A股市场状态分析 · {LAST}</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:#f4f5f6;color:#1a1a1a;font-family:-apple-system,"Segoe UI","Microsoft YaHei",sans-serif;
     line-height:1.65;font-size:15px;padding:0 0 60px}}
.wrap{{max-width:1080px;margin:0 auto;padding:0 28px}}
header{{background:#1a1a1a;color:#fff;padding:44px 0 38px;margin-bottom:34px}}
header .wrap{{padding:0 28px}}
h1{{font-size:26px;font-weight:600;letter-spacing:-.3px;margin-bottom:6px}}
.meta{{color:#8a8a8a;font-size:13px;font-variant-numeric:tabular-nums;letter-spacing:.3px}}
.lead{{margin-top:22px;padding:18px 20px;background:#252525;border-left:3px solid #c0392b;
       font-size:15.5px;line-height:1.75;color:#e8e8e8}}
.lead b{{color:#fff}}
h2{{font-size:17px;font-weight:600;margin:38px 0 6px;padding-bottom:9px;
    border-bottom:1px solid #d8d8d8;letter-spacing:.2px}}
h2 .num{{color:#c0392b;font-family:ui-monospace,monospace;margin-right:9px;font-size:14px}}
.note{{font-size:13px;color:#666;margin-bottom:18px}}
.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-top:18px}}
.card{{background:#fff;border:1px solid #e0e0e0;padding:16px 17px 14px;position:relative}}
.card-h{{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:8px}}
.nm{{font-weight:600;font-size:15px}}
.cd{{font-family:ui-monospace,monospace;font-size:11px;color:#999}}
.big{{font-size:27px;font-weight:600;font-variant-numeric:tabular-nums;letter-spacing:-.5px;line-height:1.15}}
.sub{{font-size:12.5px;color:#555;margin-top:3px;font-variant-numeric:tabular-nums}}
.sub b{{font-weight:600}}
.bar-wrap{{height:3px;background:#ececec;margin:10px 0 6px}}
.bar{{height:3px}}
.sub2{{font-size:11.5px;color:#888;font-variant-numeric:tabular-nums}}
.state{{font-size:12px;color:#2c3e50;background:#f0f2f4;padding:4px 8px;margin:9px 0 8px;
        display:inline-block;font-variant-numeric:tabular-nums}}
.fwd{{display:flex;gap:10px;align-items:baseline;font-size:12px;border-top:1px solid #eee;padding-top:8px}}
.fl{{color:#999}}
.fv{{font-weight:600;font-variant-numeric:tabular-nums}}
.badge{{position:absolute;top:14px;right:14px;font-size:10px;padding:1px 6px;border:1px solid;
        font-variant-numeric:tabular-nums;background:#fff}}
table{{width:100%;border-collapse:collapse;background:#fff;font-size:13.5px;margin-top:14px;
       font-variant-numeric:tabular-nums}}
th,td{{padding:11px 10px;border-bottom:1px solid #ececec;text-align:right;vertical-align:middle}}
thead th{{background:#1a1a1a;color:#fff;font-weight:500;font-size:12px;letter-spacing:.4px;
          border-bottom:none;text-align:center}}
tbody th{{text-align:left;font-weight:600;width:170px;line-height:1.35}}
.th-s{{display:block;font-weight:400;font-size:10.5px;color:#999;margin-top:2px}}
.cell-w{{display:block;font-size:14px;font-weight:600}}
.cell-m{{display:block;font-size:12px}}
.cell-n{{display:block;font-size:10px;color:#aaa}}
.up{{color:#c0392b}} .down{{color:#27ae60}} .flat{{color:#666}}
.na{{color:#bbb;font-size:12px}}
.trap{{background:#fff;border:1px solid #e0e0e0;border-left:3px solid #d68910;padding:15px 18px;margin-bottom:11px}}
.trap h3{{font-size:14.5px;font-weight:600;margin-bottom:5px}}
.trap h3 em{{font-style:normal;color:#d68910;font-family:ui-monospace,monospace;margin-right:7px}}
.trap p{{font-size:13.5px;color:#444}}
.trap .q{{color:#666;font-size:12.5px;margin-top:6px;padding-top:6px;border-top:1px dotted #ddd}}
.concl{{background:#fff;border:1px solid #e0e0e0;padding:20px 22px;margin-top:14px}}
.concl ul{{list-style:none}}
.concl li{{padding:8px 0 8px 18px;position:relative;font-size:14px;border-bottom:1px solid #f2f2f2}}
.concl li:last-child{{border-bottom:none}}
.concl li:before{{content:"";position:absolute;left:0;top:16px;width:5px;height:5px;background:#c0392b}}
footer{{margin-top:44px;padding-top:18px;border-top:1px solid #d8d8d8;font-size:12px;color:#888;line-height:1.8}}
code{{font-family:ui-monospace,monospace;background:#ececec;padding:1px 5px;font-size:11.5px;color:#333}}
@media(max-width:860px){{.grid{{grid-template-columns:1fr 1fr}}tbody th{{width:120px}}}}
@media(max-width:560px){{.grid{{grid-template-columns:1fr}}th,td{{padding:8px 5px;font-size:12px}}}}
</style></head><body>

<header><div class="wrap">
  <h1>A股市场状态分析</h1>
  <div class="meta">数据截至 {IDX[0]['last_date']} · 6 个宽基指数 · 全样本回测</div>
  <div class="lead">
    <b>一句话：</b>市场现在分裂成两半——上证50 跌 {abs(SH50['drawdown']):.1f}%，创业板 {abs(CYB['drawdown']):.1f}%、科创50 {abs(KC['drawdown']):.1f}%。
    历史上「深回撤 + 高波动」状态下，小盘指数后续反弹概率确实更高，但<b>六个指数给出的信号互相矛盾，因为它们的样本起点最多差 {SPAN} 年</b>（{SPAN_OLDEST} {_years.get(SPAN_OLDEST, '')} 起 vs {SPAN_NEWEST} {_years.get(SPAN_NEWEST, '')} 起）。
    下面的数字可以用，前提是先看完第三节的三个陷阱。
  </div>
</div></header>

<div class="wrap">

<h2><span class="num">01</span>当前状态总览</h2>
<div class="note">回撤 = 距过去 250 日最高点的跌幅。波动分位 = 20 日年化波动率在过去 3 年中的百分位。点位分位 = 当前收盘价在历史所有交易日中的位置。</div>
<div class="grid">{''.join(cards)}</div>

<h2><span class="num">02</span>历史同类状态下的后续收益</h2>
<div class="note">读法：找出历史上「回撤深度相同区间 + 波动率相同分档」的交易日，统计这些日子之后 N 个交易日的收益。
每格上行是胜率，下行是收益中位数，<code>n</code> 是样本数。<b>n 小于 30 的格子不要用。</b></div>
<table>
  <thead><tr><th style="text-align:left">指数 / 当前状态</th>
    <th>未来 20 日</th><th>未来 60 日</th><th>未来 120 日</th><th>未来 250 日</th></tr></thead>
  <tbody>{''.join(rows)}</tbody>
</table>

<h2><span class="num">03</span>三个必须先看清的陷阱</h2>

<div class="trap">
  <h3><em>陷阱 1</em>科创50 的「100% 胜率」是纯噪音</h3>
  <p>它在「极深回撤 × 高波」状态下只有 <b>{KC_N} 个历史样本</b>，集中在 2022 年和 2024 年初那两次暴跌里。
  样本少到这个程度，任何胜率都没有统计意义——这不是规律，是巧合。</p>
  <p class="q">判断标准：n &lt; 30 的结论直接丢弃，不要拿来当依据。</p>
</div>

<div class="trap">
  <h3><em>陷阱 2</em>中证500 和中证1000 的信号完全相反，原因是样本起点不同</h3>
  <p>中证1000 在深回撤后 250 日胜率 <b>84.2%</b>（中位 +20.7%），中证500 只有 <b>36.6%</b>（中位 −9.4%）。
  看起来中证1000 完胜，但中证1000 的数据只从 <b>2014-10</b> 开始，中证500 从 <b>2005-01</b> 开始。
  中证500 的样本里包着 2008 年（−72%）和 2015 年下半年，中证1000 一个都没经历过。</p>
  <p class="q">所以「小盘股跌深必反弹」这个结论，建立在「不会再出现 2008 年那种崩盘」的假设上。这是假设，不是事实。</p>
</div>

<div class="trap">
  <h3><em>陷阱 3</em>回撤深 ≠ 便宜</h3>
  <p>创业板指从高点跌了 <b>{abs(CYB['drawdown']):.2f}%</b>，但当前点位仍在历史 <b>{CYB['px_pct_all']}%</b> 分位、近 10 年 <b>{CYB['px_pct_10y']}%</b> 分位。
  原因很简单：它 2021 年被炒到过高位，跌一半只是回到中间。同理科创50 跌 {abs(KC['drawdown']):.0f}%，点位分位仍有 {KC['px_pct_all']}%。</p>
  <p class="q">真正「跌透」的只有中证1000——点位分位 16.6%，是六个指数里唯一处在历史低位的。</p>
</div>

<h2><span class="num">04</span>无状态条件下的基准（对照组）</h2>
<div class="note">不加任何状态筛选，全历史任意一天买入的收益分布。用来判断「当前状态」是否真的比随便哪天买入更好。</div>
<table>
  <thead><tr><th style="text-align:left">指数</th><th>20 日</th><th>60 日</th><th>120 日</th><th>250 日</th></tr></thead>
  <tbody>{''.join(brows)}</tbody>
</table>

<h2><span class="num">05</span>结论</h2>
<div class="concl"><ul>
  <li><b>市场处于分化状态，不是一个整体。</b>上证50 跌 {abs(SH50['drawdown']):.1f}%、波动率分位 {SH50['vol_pct']}%，
      说明大盘蓝筹基本没怎么跌；同期创业板 {abs(CYB['drawdown']):.1f}%、科创50 {abs(KC['drawdown']):.1f}%。用「A股跌了多少」这种说法无法描述现在。</li>
  <li><b>唯一估值和点位都到低位的宽基是中证1000</b>（点位分位 16.6%），但它的历史只有 12 年，
      没有经历过完整的长周期崩盘，84% 胜率的可信度要打折。</li>
  <li><b>沪深300 是最矛盾的一个</b>：点位在全样本 72.8% 分位，看起来不便宜；
      但第三方估值数据显示其 PE-TTM 处于近 10 年 2%–6% 分位。差异来自盈利增长——
      指数点位靠盈利抬上去了，估值反而被消化到历史极低位。这两个数并不冲突，说的是不同的事。</li>
  <li><b>「回撤幅度」是这个分析里最不可靠的单一指标。</b>它能告诉你跌了多少，不能告诉你贵不贵。
      要看估值，得用 PE/PB 分位，不能用价格分位替代。</li>
  <li><b>如果你想验证这套方法本身</b>，正确做法是把它写成可复现的回测，在不同参数（回撤档位、波动阈值、持有期）
      下跑敏感性分析。单次结果好看没用——参数一动就崩的结论，都是过拟合。</li>
</ul></div>

<footer>
  <b>数据来源</b>：新浪财经指数日线（<code>akshare.index_zh_daily_sina</code>），6 个宽基指数全历史；
  估值分位引自第三方公开数据（截至 {LAST}），口径与指数公司加权 PE 不同，仅作交叉参考。<br>
  <b>复现</b>：<code>python market_state.py</code> → <code>data/latest.json</code> → <code>python make_report.py</code><br>
  <b>免责</b>：本文是历史统计描述，不是预测，也不构成任何投资建议。历史分布不能外推到未来，
  尤其是样本区间内未包含极端情形的指数。生成时间 {data['generated']}。
</footer>

</div></body></html>"""

DOCS = os.path.join(HERE, "docs")
os.makedirs(DOCS, exist_ok=True)
out = os.path.join(DOCS, "index.html")
open(out, "w", encoding="utf-8").write(html)
print(f"[OK] {out}  {len(html)} chars  date={LAST}")
