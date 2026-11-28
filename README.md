# A-Share Market State Analyzer

It does not forecast. It answers one question that can be checked: **after history was in the same state as today, what actually happened next?**

Every result carries its sample size and a confidence flag. Anything under n=30 is labelled noise and reported as such — not dressed up as a finding.

![report screenshot](examples/screenshot.png)

---

## What it answers

1. Where does each of six broad-based Chinese equity indices stand right now? (drawdown depth, volatility percentile, price percentile)
2. After history was in the *same* state, what was the return distribution over the next 20 / 60 / 120 / 250 trading days?
3. Is the sample big enough to say anything? — **if not, it says so instead of padding the answer.**

## Why this exists

Most market commentary forecasts, and a forecast cannot be verified. This tool only does descriptive statistics: every number is reproducible, and all the code is here.

The more important difference: **it doubts its own output.** Same run, two rows apart:

```
CSI 1000  deep drawdown × high vol   n=120   250d win rate 84.2%   median +20.66%
CSI 500   deep drawdown × high vol   n=238   250d win rate 36.6%   median  -9.44%
```

CSI 1000 looks like the clear winner. But CSI 1000 history starts in 2014-10, while CSI 500 starts in 2005-01 — the CSI 500 sample contains 2008 (−72%) and the second half of 2015. CSI 1000 has lived through neither.

**That gap is not a market law, it is an 18-year difference in sample start.** The tool says so rather than hiding it.

## Quick start

```bash
pip install -r requirements.txt

python market_state.py      # fetch full history for 6 indices -> data/latest.json
python make_report.py       # read JSON -> docs/index.html
```

The whole pipeline runs in about 2 seconds (Sina source, 6 indices, 24,000+ trading days; measured 1.3 s).

## Runs on its own, daily

`.github/workflows/daily.yml` is already wired: every trading day at 08:30 UTC (16:30 Beijing, half an hour after the A-share close) it runs and commits the result back to the repo. Two steps to enable:

1. Push to GitHub, then Settings → Pages → Source: `Deploy from a branch`, branch `main`, folder `/docs`
2. If you also want the database sink, add two secrets (next section)

After that, `https://<your-user>.github.io/<repo>/` is a report page that updates itself. The commit history is the evidence that it really runs.

## Optional: write to Supabase

It runs fine without it — the script skips the sink silently. To turn it on:

1. Run `supabase/schema.sql` in the Supabase SQL editor
2. Repo Settings → Secrets and variables → Actions, add:
   - `SUPABASE_URL`: `https://xxxx.supabase.co`
   - `SUPABASE_KEY`: the **service_role key** (the anon key is read-only under RLS and will 401 on write)

`service_role` can write the whole database. Keep it in Secrets only — never commit it, never ship it to a frontend.

For local debugging, create `.env` in the repo root (already gitignored):

```
SUPABASE_URL=https://xxxx.supabase.co
SUPABASE_KEY=eyJ...
```

Table shape: one row per (trading day × index), with `unique (trade_date, index_code)` so a re-run is an upsert rather than a duplicate. The full record (horizons / baseline) lives in a `payload` jsonb column, so the query layer can change without a migration.

## What the output looks like

One block per index in `market_state.json`:

```json
{
  "name": "CSI 1000",
  "close": 5982.91,
  "drawdown": -33.19,
  "vol20_annual": 38.6,
  "vol_pct": 95.3,
  "state": "D deep drawdown(-25~-40%) × high vol",
  "horizons": {
    "250": { "n": 120, "winrate": 84.2, "median": 20.66,
             "p10": -3.44, "p90": 46.90, "worst": -7.40 }
  },
  "baseline": { "250": { "winrate": 48.6, "median": -0.83 } }
}
```

`baseline` is the unconditional distribution — every day in history, no state filter. **Without it you cannot tell whether the current state is actually better than buying on a random day.**

## Method

**How state is defined** (two dimensions, both reproducible formulas):

| Dimension | Rule |
|---|---|
| Drawdown depth | `close / max(close, last 250 days) - 1`, 5 buckets |
| Volatility level | 20-day stdev of log returns × √252, percentile over the last 750 days, 3 buckets |

**Conditional returns**: find every historical day in the same (drawdown bucket × volatility bucket), then measure the return over the following N trading days. That is the `n / winrate / median / p10 / p90 / worst` in the output.

## Three traps you have to know about

These sit at the top of the report because they matter more than any single number.

**1. A thin bucket is not a signal.**
STAR 50's 250-day bucket holds 85 observations — and they are not independent: 250-day windows overlap, and the observations cluster in the 2022 and early-2024 selloffs. The effective sample is far smaller than 85. Treat the win rate there as a range, not a point. Below n=30 the report greys the cell out entirely.

**2. Different start dates make percentiles incomparable.**
CSI 1000 has 12 years of history, CSI 500 has 21, CSI 300 has 24. The same "historical percentile" does not mean the same thing across indices. When comparing percentiles across indices, check `hist_start` first.

**3. A deep drawdown is not the same as cheap.**
ChiNext is 44.10% below its high, yet its price still sits at the 75.4th percentile of its own history, because it was bid to an extreme in 2021 — halving it only returns it to the middle. Valuation needs PE/PB percentiles; **a price percentile is not a substitute.**

## Known limitations

Listed honestly, because these are exactly the next things to fix:

- **Price only, no valuation.** CSI 300 is the counter-example: price is at the 80.1st percentile of its full history, while PE-TTM sits in the bottom 2–6% of the last ten years. Earnings growth lifted the index while valuation was digested to a historic low. The two numbers are not in conflict — they describe different things.
- **No trading costs, no T+1 constraint.** These are raw returns: no commission, no stamp duty, no slippage, and no A-share T+1 or price-limit rules.
- **The buckets are hand-drawn.** 5 drawdown bands × 3 volatility bands = 15 cells. Move a boundary and a conclusion can flip. That is precisely where a sensitivity analysis belongs.
- **Description, not prediction.** A historical distribution does not extrapolate to the future, especially for indices whose sample never contained an extreme regime.

## Data source

`akshare.index_zh_daily_sina` — Sina Finance daily index bars, no token, free.

Note: akshare renamed a large number of endpoints as of 1.20.44 (`stock_zh_index_daily` → `index_zh_daily_sina`, and others); the error message tells you the new name. The Eastmoney source (`push2`) rate-limits by IP with a 5-minute penalty, so this project uses Sina.

## Layout

```
market_state.py              fetch -> features -> conditional return stats -> data/latest.json
make_report.py               JSON -> single-file HTML (no external deps, opens offline)
db.py                        optional: upsert into Supabase, skipped when unconfigured
supabase/schema.sql          table + RLS policies + common queries
.github/workflows/daily.yml  runs once per trading day and commits the result

data/latest.json             latest snapshot (committed — this is the "it runs" evidence)
docs/index.html              generated report, published by GitHub Pages
examples/                    archive of one earlier run
output/                      legacy path, gitignored
```

## License

MIT
