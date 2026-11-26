# Research protocol v0.1

## Hypothesis

At least one precisely defined price pattern, possibly conditional on fully closed D1/H4/H1 direction, may have positive net expectancy for next-open M5 or M15 entries after realistic trading costs. This is unproven.

## Inputs and provenance

Use broker-exported bid OHLC, tick volume and spread snapshots for M5/M15/H1/H4/D1; M1 and real ticks are needed later for fill-order resolution. Record symbol, broker, timezone history, contract size, point, tick size/value, stop/freeze levels, commission, swap, and extraction window. The CLI writes SHA-256 for each input file. It rejects duplicate/out-of-order timestamps, invalid OHLC and ambiguous naive local times. Gaps, zero volume, absent spread and range outliers are counts for review, not automatically repaired.

## Candidate definitions

The executable specification is `signals_at` in `src/ict_statistical_edge/patterns.py`. All windows exclude the current closed candle unless stated. Each event is indexed by pattern, direction and signal candle; simultaneous distinct patterns remain separate candidate observations, not independent trade profits.

| Candidate | Closed-bar trigger |
| --- | --- |
| Engulfing | Opposite previous/current candle bodies; current body covers previous body. |
| Pin rejection | Body ≤35% of range; rejection wick ≥2× body and ≥50% of range; close in rejecting half. |
| Inside breakout | Previous bar strictly inside its predecessor; current close breaks the mother bar. |
| Outside reversal | Current high/low engulf previous range and close in the opposite outer third. |
| Range breakout | Current close exceeds the previous 20-bar high or low. |
| False breakout | Current wick pierces previous 20-bar extreme, closes back inside with reversal body. |
| Liquidity sweep | Current wick pierces five-bar extreme, closes inside with reversal body ≥0.5 ATR. |
| Trend pullback | SMA10/SMA20 trend, opposite previous candle and current close beyond its extreme. |
| Compression breakout | Previous five-bar mean range ≤65% of preceding fifteen-bar mean; current close breaks five-bar box. |
| Fair value gap | Current low above two-bars-ago high or high below its low, with current body ≥0.8 ATR. |

These are research definitions, not assertions that canonical ICT concepts are faithfully or profitably captured. No OB, SMT, MSS, session/news or liquidity-target claim is made yet. ATR uses 14 closed candles ending on signal candle. A future swing-based pattern needs explicit right-hand confirmation time.

## Screen and decision rule

The first screen uses next-bar market entry and ATR stop with configurable RR and maximum holding bars. Bid OHLC is treated as bid; asks are bid plus the bar's spread snapshot. Assumed slippage is charged at both sides, commission in R once. Timeout exits at the last candle close. When an OHLC candle crosses both barriers, stop wins. Gapped stop fills at the worse bar open; target gaps receive no price improvement. Signals whose path crosses missing bars are excluded. R already includes costs and must not have costs subtracted again.

The tool reports train/validation candidate counts and groups by time partition, direction and MTF state (aligned, opposed, mixed, insufficient/neutral). HTF direction uses SMA10 versus SMA20 of **fully closed** D1/H4/H1 bars. M5 also uses fully closed M15 SMA direction as an initial setup proxy. This does not model an ICT M15 setup. Pattern lookbacks crossing a missing candle are excluded. The final 20% holdout outcomes are sealed; only their count is exposed. The tool does not rank candidates. Only groups with ≥100 observations cease to be labeled `INSUFFICIENT EVIDENCE`, but that count alone does not establish independence or edge. A candidate must later pass block bootstrap, walk-forward, multiple-testing review, calibration where probabilities are estimated, spread/slippage stress, real ticks, MT5 parity and demo forward testing. Target OOS profit factor >1.2 is a screening target, not proof.

## Acceptance gate for a trading EA

Freeze the candidate and cost model before opening the final holdout. Publish dates, sample counts, excluded data, Wilson intervals, net R, profit factor, drawdown, regimes and all rejected rules. Compare M5/M15 on the same broker data. If the estimated edge loses sign under plausible cost stress, is underpowered, or cannot be reproduced on MT5 real ticks, record `NO VALIDATED EDGE` and keep execution disabled.

## Executed research gate

The 2026-11-18 EURUSD broker export and all eight scenario screens are documented in [the Phase 2–7 gate report](../reports/PHASE2_TO_7_GATE.md). No adequately sampled validation cell had positive net expectancy under the tested rules, including the zero-assumed-slippage/commission sensitivity run. A later audit found that the original simulator could calculate outcomes using holdout prices across the validation boundary, although it did not publish holdout performance groups. The simulator now prevents this access; future final evaluation requires a fresh, previously unused holdout. The trading EA has not been built. Future hypotheses require a separately frozen protocol and should not be retrofitted to these validation outcomes.
