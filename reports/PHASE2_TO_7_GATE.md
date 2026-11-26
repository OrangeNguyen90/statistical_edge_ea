# Phase 2–7 research and deployment gate — 2026-11-18

## Decision

**NO VALIDATED EDGE / NO TRADE.** Real broker OHLC data were collected and the first price-pattern and MTF screens were executed. No validation cell with at least 100 observations had positive average net R across the six predeclared reward/risk targets. A subsequent audit identified a holdout-boundary defect described below; the original holdout cannot be claimed strictly sealed. The trading EA, model export and live execution are therefore blocked by the project's own acceptance rule. This is a finding about the tested definitions, data window and assumptions; it is not a claim that all ICT or price-action ideas fail.

## Subsequent correction: holdout boundary

The original simulator could process holdout prices for signals shortly before the validation cutoff before dropping outcomes that crossed the cutoff from the reported groups. No holdout performance groups were published, but some outcomes were calculated internally and the aggregate evaluated-signal count could include them. The simulator has since been changed to stop before reading prices from a bar closing after the cutoff, while retaining outcomes ending at or before it. The historical JSON reports and figures below have not been overwritten. A future final evaluation requires a fresh, previously unused holdout under a frozen protocol; these historical results alone do not establish an edge.

On 2026-11-19 the baseline RR 1:2 screen was rerun with matching input hashes and the corrected simulator. Its train and validation groups matched the historical report exactly for both timeframes. The evaluated-signal count fell from 61,733 to 61,720 for M5 and from 20,192 to 20,185 for M15, while holdout signal counts were unchanged. This comparison covers the baseline only; the other seven scenarios have not been rerun for this correction.

## Phase 2: source and data quality

The connected MT5 terminal was `Exness-MT5Trial6`. A read-only Python `copy_rates_range` export produced UTC bid OHLC, tick volume, real volume and bar spread snapshots for EURUSD from 2025-08-01 through the last bar on 2026-10-30. The requested end, 2026-11-01, was exclusive. The source metadata records terminal/package versions, symbol specification, extraction timestamp and SHA-256 for each CSV. The terminal's `maxbars` setting was 100,000, limiting M5 availability to roughly 15 months; the preferred 3–5 year history was not obtained. Earlier cached history in the terminal directory was not treated as an exportable dataset.

| Frame | Rows | Gaps | Other than weekend-like gaps | Spread median / p99 (points) | Suspect range outliers |
| --- | ---: | ---: | ---: | ---: | ---: |
| M5 | 93,165 | 104 | 39 | 6 / 37 | 49 |
| M15 | 31,091 | 67 | 2 | 6 / 34 | 16 |
| H1 | 7,773 | 67 | 2 | 6 / 16 | 8 |
| H4 | 2,011 | 67 | 2 | 6 / 6 | 0 |
| D1 | 391 | 65 | 0 | 6 / 6 | 0 |

There were no duplicate timestamps, invalid OHLC, missing spread snapshots or zero tick-volume bars. Most M5 non-weekend gaps were single missing rollover candles; Christmas and New Year closures also appear. The outlier count is a review flag based on bar range versus the preceding 20 bars, not evidence of bad quotes. Across **complete** lower-frame groups, OHLC and tick-volume reconciliation found zero mismatches: 30,987 M5→M15, 7,772 M15→H1, 1,876 H1→H4 and 324 H4→D1 groups. Groups with missing child candles were excluded from that reconciliation. Spread snapshots do not supply the bid/ask tick path. No historical commission schedule or real-tick archive was verified.

## Phase 2–3: patterns and MTF screen

The ten explicit, non-repainting closed-bar candidate definitions are in the research protocol and executable detector. Signals whose 20-bar lookback crosses a missing candle are excluded. D1/H4/H1 direction uses only fully closed candles; M5 also uses fully closed M15. This M15 proxy is a moving-average direction, not a confirmed ICT setup. Each distinct pattern signal is an observation; simultaneous and nearby signals can overlap and must not be interpreted as an executable portfolio or independent trades.

The baseline screen uses next-bar market entry, ATR(14) stop distance, fixed 24-bar horizon, broker spread snapshot on entry and each exit bar, two points of assumed slippage on each side, and an assumed 0.05R round-turn commission. Ambiguous same-bar stop/target cases are charged as stops. Outcomes crossing missing bars or a partition boundary are excluded from groups. The train/validation/final time windows are chronological 60/20/20; the validation window is approximately 2026-05-01 to 2026-07-31. The reports expose **counts** for final-holdout signals (15,155 M5 and 5,260 M15 at each fixed-RR screen); see the correction above concerning outcomes computed internally across the boundary.

For RR 1:2, validation contains 15,427 M5 pattern observations with pooled mean approximately **−0.5421R** and 5,045 M15 observations with pooled mean approximately **−0.3312R**. The means are pooled from rounded group means, so are approximate. The 60 MTF/pattern/direction cells per frame included 25 M5 and 16 M15 cells with at least 100 observations; **none** of these cells had positive average net R. The best eligible M5 cell was `engulfing / buy / opposed` (n=209, −0.3580R, PF=0.5797). The best eligible M15 cell was `false_breakout / sell / mixed` (n=107, −0.1814R, PF=0.7517). Positive cells below 100 observations exist and are labeled insufficient evidence; for example, an M15 liquidity-sweep sell/opposed cell has only two observations.

For RR 1:2, M5 alignment aggregate means were −0.5516R aligned (1,038 observations), −0.4581R opposed (1,024), and −0.5478R mixed (13,365). M15 values were −0.2843R aligned (688), −0.3578R opposed (676), and −0.3351R mixed (3,681). These are descriptive aggregates with overlapping events, not a statistical demonstration that one MTF condition improves tradable returns. M5 and M15 use the same symbol and cost rule but different bar horizons and event sets, so raw aggregate returns are not a direct strategy comparison.

## Phase 5: fixed R:R and cost sensitivity

Each row below gives the highest validation-cell mean among cells with at least 100 observations. Every one remains negative after spread, assumed slippage and assumed commission. The same input hashes were checked across all eight scenario reports.

| Fixed RR | Best eligible M5 mean / PF | Best eligible M15 mean / PF | Positive eligible cells |
| --- | ---: | ---: | ---: |
| 1:1.5 | −0.3819R / 0.5245 | −0.1856R / 0.7282 | 0 |
| 1:2 | −0.3580R / 0.5797 | −0.1814R / 0.7517 | 0 |
| 1:2.5 | −0.3230R / 0.6341 | −0.1021R / 0.8616 | 0 |
| 1:3 | −0.2524R / 0.7176 | −0.0501R / 0.9330 | 0 |
| 1:4 | −0.2600R / 0.7161 | −0.0673R / 0.9147 | 0 |
| 1:5 | −0.2751R / 0.7050 | −0.0536R / 0.9329 | 0 |

At RR 1:2, a favorable lower-cost scenario (zero slippage and zero assumed commission, still including broker spread snapshots) also had **zero** positive cells with n≥100; best M5 −0.1772R / PF 0.7589 and best M15 −0.0136R / PF 0.9789. Doubling assumed slippage to four points per side and commission to 0.10R worsened the best cells to M5 −0.5431R / PF 0.4446 and M15 −0.2793R / PF 0.6502. Scenario samples vary slightly because a wider spread/slippage can move a stop to the entry bar or change whether a path reaches a missing bar.

These tests cover only market entry and one ATR stop. Limit orders, swing/structure/OB stops, MAE/MFE, partial exits, trailing exits and liquidity targets are **not** evaluated. They cannot be credited with better performance without a separate frozen protocol and data.

## Phase 4, 6 and 7 gate

No positive, adequately sampled conditional baseline survived the initial validation screen. Training increasingly flexible ML or deep-learning models against these overlapping observations would create a large selection search with a short validation window. No model, calibrated probability or exported weights are claimed. No final-holdout performance report, real-tick MT5 Strategy Tester, Python/MQL5 parity, demo forward test or live execution was produced. No MQL5 trading EA was compiled or activated. The existing MQL5 export script has not been compiled in this environment.

To reopen these phases, first obtain longer broker history and tick data with documented account costs; explicitly define new entry/stop/setup hypotheses and an opportunity de-duplication rule; run train-only walk-forward selection and time-block uncertainty estimates; then freeze a single candidate before opening a fresh, previously unused final holdout. Require positive net expectancy and adequate uncertainty bounds across cost and regime stress, real-tick parity, and demo shadow validation. Until then the only supported decision is **NO TRADE**.

## Reproduction and limitations

Primary evidence: [source metadata](../datasets/Exness-MT5Trial6/EURUSD/EURUSD_source.json) and five CSV files in [the local dataset directory](../datasets/Exness-MT5Trial6/EURUSD/), [basic quality checks](./generated/EURUSD_quality.json), [quality profile](./generated/EURUSD_quality_profile.json), [scenario comparison](./generated/EURUSD_scenarios.json), and the eight screen reports in [the generated directory](./generated/). Raw CSVs are local and Git-ignored; preserve them with their hashes for reproducibility. The research code is an OHLC screening simulator, not a broker fill engine. Commission is an assumed constant R per event rather than a verified cash commission divided by actual risk. The bid/ask path, news calendar, session effects, alternative symbols and multi-year regime coverage remain unavailable or untested. No statement about realized profitability follows from these screens.
