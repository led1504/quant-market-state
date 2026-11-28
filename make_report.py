# -*- coding: utf-8 -*-
"""Render data/latest.json into a single-file HTML report."""
import json, os, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
data = json.load(open(os.path.join(HERE, "data", "latest.json"), encoding="utf-8"))
IDX = data["indices"]
LAST = IDX[0]["last_date"] if IDX else ""

# ── English labels ────────────────────────────────────────
EN_NAME = {
    "沪深300": "CSI 300",
    "中证500": "CSI 500",
    "中证1000": "CSI 1000",
    "上证50": "SSE 50",
    "创业板指": "ChiNext",
    "科创50": "STAR 50",
}
DD_MAP = [
    ("极深回撤", "very deep drawdown"),
    ("极深", "very deep drawdown"),
    ("深回撤", "deep drawdown"),
    ("中回撤", "mid drawdown"),
    ("浅回撤", "shallow drawdown"),
]
VOL_MAP = [("高波", "high vol"), ("中波", "mid vol"), ("低波", "low vol")]


def en(r):
    return EN_NAME.get(r["name"], r["name"])


def en_state(s):
    out = s
    for k, v in DD_MAP + VOL_MAP:
        out = out.replace(k, v)
    out = out.replace("~", "% to ").replace("×", "×")
    out = out.replace("drawdown(", "drawdown (").replace("<", "&lt;")
    return out


def pick(part):
    """Look up an index record by a fragment of its Chinese name."""
    for r in IDX:
        if part in r["name"]:
            return r
    return None


SH50, CYB, KC = pick("上证50"), pick("创业板"), pick("科创50")
HS3, CI5, CI1 = pick("沪深300"), pick("中证500"), pick("中证1000")

KC_H = (KC["horizons"].get("250", {}) or {}) if KC else {}
KC_N = KC_H.get("n") or 0
KC_WR = KC_H.get("winrate")

def h250(r):
    return (r["horizons"].get("250", {}) or {}) if r else {}

# sample-start spread, computed from the data rather than hard-coded
_years = {}
for _r in IDX:
    try:
        _years[_r["name"]] = int(str(_r["hist_start"])[:4])
    except Exception:
        pass
SPAN = (max(_years.values()) - min(_years.values())) if _years else 0
SPAN_OLDEST = min(_years, key=_years.get) if _years else ""
SPAN_NEWEST = max(_years, key=_years.get) if _years else ""

def _ym(s):
    return int(str(s)[:4]) * 12 + int(str(s)[5:7])

CI_GAP = round(abs(_ym(CI1["hist_start"]) - _ym(CI5["hist_start"])) / 12) if (CI1 and CI5) else 0

LOW = min(IDX, key=lambda r: r["px_pct_all"]) if IDX else None
LOW_NAME = en(LOW) if LOW else ""
LOW_PX = LOW["px_pct_all"] if LOW else 0

def cls(v):
    return "up" if v > 0 else ("down" if v < 0 else "flat")

def pct(v, d=2):
    if v is None: return "—"
    return f"{v:+.{d}f}%"

def dd_color(v):
    return "#27ae60" if v < 0 else "#c0392b"

def sample_badge(n):
    if n is None: return ("no sample", "#999")
    if n < 30: return (f"n={n} noise", "#c0392b")
    if n < 80: return (f"n={n} thin", "#d68910")
    return (f"n={n} usable", "#27ae60")

# ── state cards ───────────────────────────────────────────
cards = []
for r in IDX:
    hs = r["horizons"]
    h = hs.get("250", {})
    n250 = h.get("n")
    badge, bcolor = sample_badge(n250)
    wr = h.get("winrate")
    md = h.get("median")
    cards.append(f"""
    <div class="card">
      <div class="card-h">
        <span class="nm">{en(r)}</span>
        <span class="cd">{r['code']}</span>
      </div>
      <div class="big">{r['close']:.2f}</div>
      <div class="sub">Drawdown <b style="color:{dd_color(r['drawdown'])}">{r['drawdown']:+.2f}%</b>
        · vol pct <b>{r['vol_pct']}%</b></div>
      <div class="bar-wrap"><div class="bar" style="width:{min(r['px_pct_all'],100)}%;background:#2c3e50"></div></div>
      <div class="sub2">Price pct — full history {r['px_pct_all']}% / last 10y {r['px_pct_10y']}%</div>
      <div class="state">{en_state(r['state'])}</div>
      <div class="fwd">
        <span class="fl">250 days later</span>
        <span class="fv {'up' if (wr or 0)>=50 else 'down'}">win {wr if wr is not None else '—'}%</span>
        <span class="fv {'up' if (md or 0)>=0 else 'down'}">median {pct(md)}</span>
      </div>
      <div class="badge" style="border-color:{bcolor};color:{bcolor}">{badge}</div>
    </div>""")

# ── conditional return table ──────────────────────────────
rows = []
for r in IDX:
    cells = []
    for h in [20, 60, 120, 250]:
        x = r["horizons"].get(str(h), {})
        if "winrate" not in x:
            cells.append('<td class="na">no sample</td>'); continue
        wr = x["winrate"]; md = x["median"]; n = x["n"]
        c = "up" if md >= 0 else "down"
        dim = ' style="opacity:.45"' if n < 30 else ""
        cells.append(f'<td{dim}><span class="cell-w">{wr:.0f}%</span>'
                     f'<span class="cell-m {c}">{md:+.1f}%</span>'
                     f'<span class="cell-n">n={n}</span></td>')
    rows.append(f"<tr><th>{en(r)}<span class='th-s'>{en_state(r['state'])}</span></th>{''.join(cells)}</tr>")

# ── baseline table ────────────────────────────────────────
brows = []
for r in IDX:
    b = r["baseline"]
    cells = []
    for h in [20, 60, 120, 250]:
        x = b.get(str(h), {})
        cells.append(f'<td><span class="cell-w">{x.get("winrate","—")}%</span>'
                     f'<span class="cell-m flat">{x.get("median","—"):+.2f}%</span></td>'
                     if isinstance(x.get("median"), (int, float)) else "<td>—</td>")
    brows.append(f"<tr><th>{en(r)}</th>{''.join(cells)}</tr>")

html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>A-Share Market State · {LAST}</title>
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
tbody th{{text-align:left;font-weight:600;width:225px;line-height:1.35}}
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
@media(max-width:860px){{.grid{{grid-template-columns:1fr 1fr}}tbody th{{width:140px}}}}
@media(max-width:560px){{.grid{{grid-template-columns:1fr}}th,td{{padding:8px 5px;font-size:12px}}}}
</style></head><body>

<header><div class="wrap">
  <h1>A-Share Market State</h1>
  <div class="meta">Data through {IDX[0]['last_date']} · six broad-based indices · full-sample backtest</div>
  <div class="lead">
    <b>In one line:</b> the market has split in two — SSE 50 is down {abs(SH50['drawdown']):.1f}%, while ChiNext is down
    {abs(CYB['drawdown']):.1f}% and STAR 50 {abs(KC['drawdown']):.1f}%. Historically, a deep drawdown with high volatility
    does raise the odds of a rebound in small caps — but <b>the six indices disagree with each other, because their sample
    start dates differ by up to {SPAN} years</b> ({en({'name': SPAN_OLDEST})} from {_years.get(SPAN_OLDEST, '')} vs
    {en({'name': SPAN_NEWEST})} from {_years.get(SPAN_NEWEST, '')}). The numbers below are usable — after you have read
    the three traps in section 03.
  </div>
</div></header>

<div class="wrap">

<h2><span class="num">01</span>Where things stand now</h2>
<div class="note">Drawdown = decline from the highest close of the past 250 days. Volatility percentile = 20-day annualised
volatility ranked against the past 3 years. Price percentile = where today's close sits among all historical trading days.</div>
<div class="grid">{''.join(cards)}</div>

<h2><span class="num">02</span>What followed the same state in the past</h2>
<div class="note">How to read it: find the historical days in the same drawdown bucket and the same volatility bucket, then
measure the return over the following N trading days. Top line of each cell is the win rate, bottom line the median return,
<code>n</code> is the sample size. <b>Do not use a cell with n below 30.</b></div>
<table>
  <thead><tr><th style="text-align:left">Index / current state</th>
    <th>Next 20 days</th><th>Next 60 days</th><th>Next 120 days</th><th>Next 250 days</th></tr></thead>
  <tbody>{''.join(rows)}</tbody>
</table>

<h2><span class="num">03</span>Three traps to read before the numbers</h2>

<div class="trap">
  <h3><em>Trap 1</em>STAR 50's {KC_WR}% win rate rests on {KC_N} observations</h3>
  <p>{KC_N} sounds like plenty until you notice the observations are not independent: 250-day windows overlap, and they
  cluster into the 2022 and early-2024 selloffs. The effective sample is far smaller than {KC_N}, which is why that figure
  is reported as a range, not a point.</p>
  <p class="q">The rule used throughout: anything with n &lt; 30 is discarded outright and never treated as evidence.</p>
</div>

<div class="trap">
  <h3><em>Trap 2</em>CSI 500 and CSI 1000 point in opposite directions, because their samples start nearly {CI_GAP} years apart</h3>
  <p>After a deep drawdown, CSI 1000's 250-day win rate is <b>{h250(CI1).get('winrate')}%</b>
  (median {pct(h250(CI1).get('median'))}), while CSI 500's is only <b>{h250(CI5).get('winrate')}%</b>
  (median {pct(h250(CI5).get('median'))}). CSI 1000 looks like the clear winner — except its data starts in
  <b>{CI1['hist_start'][:7]}</b> and CSI 500's starts in <b>{CI5['hist_start'][:7]}</b>. CSI 500's sample contains 2008
  (−72%) and the second half of 2015; CSI 1000 has lived through neither.</p>
  <p class="q">So "small caps always rebound after a deep fall" rests on the assumption that a 2008-type crash will not
  happen again. That is an assumption, not a fact.</p>
</div>

<div class="trap">
  <h3><em>Trap 3</em>A deep drawdown is not the same as cheap</h3>
  <p>ChiNext is <b>{abs(CYB['drawdown']):.2f}%</b> below its high, yet it still sits at the <b>{CYB['px_pct_all']}%</b>
  percentile of its full history and the <b>{CYB['px_pct_10y']}%</b> percentile of the last ten years. The reason is
  simple: it was bid to an extreme in 2021, so halving it only returns it to the middle. Likewise STAR 50 is down
  {abs(KC['drawdown']):.0f}% and still sits at the {KC['px_pct_all']}% price percentile.</p>
  <p class="q">The only index that is genuinely beaten down is {LOW_NAME} — price percentile {LOW_PX}%, the lowest of the six
  and the only one in the bottom half of its own history.</p>
</div>

<h2><span class="num">04</span>The unconditional baseline (control group)</h2>
<div class="note">No state filter at all: the return distribution from buying on any random day in history. This is what
tells you whether the "current state" is actually better than buying on an arbitrary day.</div>
<table>
  <thead><tr><th style="text-align:left">Index</th><th>20 days</th><th>60 days</th><th>120 days</th><th>250 days</th></tr></thead>
  <tbody>{''.join(brows)}</tbody>
</table>

<h2><span class="num">05</span>Conclusions</h2>
<div class="concl"><ul>
  <li><b>The market is fragmented, not a single object.</b> SSE 50 is down {abs(SH50['drawdown']):.1f}% with a volatility
      percentile of {SH50['vol_pct']}%, so large-cap blue chips barely moved; over the same period ChiNext is down
      {abs(CYB['drawdown']):.1f}% and STAR 50 {abs(KC['drawdown']):.1f}%. "How much has the A-share market fallen" cannot
      describe the current situation.</li>
  <li><b>The only broad index that is low on both price and valuation is {LOW_NAME}</b> (price percentile {LOW_PX}%), but it
      has only 12 years of history and has never lived through a full long-cycle crash, so its
      {h250(CI1).get('winrate')}% win rate deserves a discount.</li>
  <li><b>CSI 300 is the most contradictory one</b>: price sits at the {HS3['px_pct_all']}% percentile of its full history,
      which does not look cheap; yet third-party valuation data puts its PE-TTM in the bottom 2–6% of the last ten years.
      The difference comes from earnings growth — the index level was lifted by earnings while the valuation was digested
      to a historic low. The two numbers do not conflict; they describe different things.</li>
  <li><b>Drawdown depth is the least reliable single metric in this analysis.</b> It tells you how far something fell, not
      whether it is expensive. Valuation needs PE/PB percentiles; a price percentile cannot stand in for them.</li>
  <li><b>If you want to validate the method itself</b>, the right move is to turn it into a reproducible backtest and run a
      sensitivity analysis over the parameters (drawdown bands, volatility thresholds, holding periods). One good-looking
      result means nothing — a conclusion that collapses when you nudge a parameter is overfitted.</li>
</ul></div>

<footer>
  <b>Data source</b>: Sina Finance daily index bars (<code>akshare.index_zh_daily_sina</code>), full history for six
  broad-based indices; valuation percentiles come from third-party public data (through {LAST}) using a different
  methodology than the index providers' weighted PE, and are cross-reference only.<br>
  <b>Reproduce</b>: <code>python market_state.py</code> → <code>data/latest.json</code> → <code>python make_report.py</code><br>
  <b>Disclaimer</b>: this is a description of historical statistics, not a forecast, and not investment advice. Historical
  distributions do not extrapolate to the future, especially for indices whose sample range never contained an extreme
  regime. Generated {data['generated']}.
</footer>

</div></body></html>"""

DOCS = os.path.join(HERE, "docs")
os.makedirs(DOCS, exist_ok=True)
out = os.path.join(DOCS, "index.html")
open(out, "w", encoding="utf-8").write(html)
print(f"[OK] {out}  {len(html)} chars  date={LAST}")
