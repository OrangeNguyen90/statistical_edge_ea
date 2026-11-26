# Exploratory ML experiment protocol — 2026-11-19

This protocol fixes one exploratory implementation comparison before its first run. It does not establish a trading strategy or reopen the project's final holdout. All earlier research, including the former validation and holdout, has already informed the project; a genuinely new, untouched final period is required for any later claim of generalization.

## Data and event definition

Use the locally exported Exness-MT5Trial6 EURUSD M15 bid bars. Include only bars closed no later than 2026-05-01 00:00 UTC, before the original M15 train cutoff (2026-05-01 12:27 UTC). The report records the full source file hash and the exact development cutoff; the hash does not imply that prices after the cutoff are used to build examples. Patterns, features and labels are defined in `ml_dataset.py`. Each distinct detected pattern is a separate observation; multiple observations can share a candle or have overlapping holding periods and are not independent or an executable portfolio.

Features use the signal candle and its 20 predecessors, including pattern identity and direction. Labels are profitable net R (`net_r > 0`) from the existing OHLC simulator: 1 ATR stop, reward/risk 2, horizon 24 bars, point 0.00001, two points slippage on each side and 0.05R commission per event. These are assumptions, not verified broker charges. Require the entire horizon to be present and continuous within the development prefix before accepting a signal, regardless of when its simulated outcome ends; ambiguous bars resolve as stops. Exclusion of incomplete or interrupted paths can still introduce selection bias; this is not a real-tick execution test.

## Fixed evaluation

Use expanding chronological training windows and four disjoint test windows in UTC: [2026-01-01, 2026-02-01), [2026-02-01, 2026-03-01), [2026-03-01, 2026-04-01), [2026-04-01, 2026-05-01). Training uses only earlier signals with their full 24-bar maximum horizon ending by each test start; test signals must have the full horizon ending by test end. This excludes boundary events regardless of whether their actual outcome would end early. All simultaneous signals stay on the same side of a time boundary. Fit feature normalization only on each training fold. No random train/test split, hyperparameter search, calibration or threshold selection is performed.

Compare no-trade, always taking the signal, logistic regression and a two-hidden-layer ReLU neural network (8 and 4 units) on identical eligible events. Both classifiers use a fixed probability threshold of 0.5, full-batch binary cross-entropy gradient descent for 80 epochs at learning rate 0.03, L2 weight penalty 0.001 and seed 42. These are illustrative fixed settings, not optimized choices. Predictions and performance are exploratory; a 0.5 threshold is not a cost-optimal policy and predicted probabilities are not assumed calibrated. Compare counts, class balance, classification loss, selection rate and net R where provided. Costs are already in net R and must not be subtracted twice. Any implementation changes or subsequent model variants are additional trials, not independent confirmations.

## Evidence and decision limits

Persist input hash, costs, windows, random seed, versions, counts, all model results and exclusions. Treat the output as development evidence, not a final out-of-sample result; these dates have previously been studied in other screens. Do not infer a deployable equity curve from overlapping events. A later frozen candidate requires a fresh final period, careful account of all tried configurations and thresholds, time-block uncertainty with sensitivity to block length, realistic execution and verified costs, tick-based parity, and demo forward testing. The project remains **NO VALIDATED EDGE / NO TRADE**.

## Research basis

- Sullivan, Timmermann and White, [Data-Snooping, Technical Trading Rule Performance, and the Bootstrap](https://doi.org/10.1111/0022-1082.00163): selecting among many trading rules can inflate apparent performance; assessing the full tested universe matters.
- Gu, Kelly and Xiu, [Empirical Asset Pricing via Machine Learning](https://doi.org/10.1093/rfs/hhaa009): nonlinear methods can improve prediction in their equity setting; this does not establish an FX intraday edge.
- Politis and Romano, [The Stationary Bootstrap](https://doi.org/10.1080/01621459.1994.10476870): block resampling addresses dependence under assumptions; it does not guarantee validity under structural breaks or correct for unrecorded selection.
- Kapoor and Narayanan, [Leakage and the Reproducibility Crisis in ML-based Science](https://pmc.ncbi.nlm.nih.gov/articles/PMC10499856/): emphasizes documenting leakage pathways and the research pipeline.
