# M5 conditional outcome experiment — frozen 2026-11-26

Trial ID: `M5-COND-001`. This is an additional development trial after the previous pattern screens and M15 binary experiment. Existing EURUSD history has been examined; none of these dates is a fresh final holdout. This protocol is recorded before the first run of the new command.

## Question and hypothesis

Can a small neural classifier using fully closed multi-timeframe context improve the probability forecast of a fixed M5 candidate's three OHLC-policy outcomes relative to training frequencies and the same classifier without that context? The null is no improvement in development walk-forward log loss and Brier score. A favorable result would motivate a new frozen experiment, not deployment.

## Population and labels

Use the five existing broker CSVs, EURUSD M5/M15/H1/H4/D1, retaining only candles closed by 2026-05-01 00:00 UTC for feature/label construction. Read and validate the full files and hash them for provenance; the later suffix supplies no examples. Use existing ten closed-bar pattern definitions, preserving distinct simultaneous pattern events. Events overlap and are not independent executable trades.

Entry is next M5 open, stop is 1 signal-time ATR, target 2R, horizon 24 M5 bars (two hours). Costs retain the old assumptions: point 0.00001, two points of slippage on each side, observed bar spread held constant within that bar, commission 0.05R round turn. They are not verified broker charges. Require the complete planned label horizon to be continuous and inside the development prefix regardless of early exit. Preserve exclusion counts.

The fixed class order is WIN, LOSS, TIMEOUT. WIN maps target/target_gap, LOSS maps stop/stop_gap/ambiguous_stop, TIMEOUT maps timeout. Simultaneous TP/SL in an OHLC candle uses the pessimistic stop convention; retain and count ambiguity. These labels estimate the simulator policy, not observed tick-level first-touch probabilities. A profitable timeout remains TIMEOUT. Class probabilities sum to one.

Use the existing causal M5 pattern and price features plus direction, stop ATR, target R and horizon. These candidate parameters are fixed in this trial, so no result establishes generalization across SL/TP/horizon choices. No next-open price is an input feature. Higher-timeframe features are bar-count summaries from the last closed bar and its twenty observed predecessors, available at the M5 signal close. Preserve availability timestamps and gap counts. Require latest HTF close age no greater than that timeframe's duration; exclude missing/stale context. Historical gaps in a bar-count context are disclosed, without inventing a broker session calendar. Compare every model on identical context-eligible events.

## Chronological design

Four disjoint monthly evaluation windows: January, February, March and April 2026 UTC. For each month, reserve its preceding fourteen calendar days for temperature calibration. Training uses earlier events whose entire planned horizon ends at least two hours before calibration starts. Calibration uses events starting in its fourteen-day window whose entire planned horizon ends at least two hours before the evaluation starts. Evaluation events must have their entire planned horizon end within the month. These full-horizon exclusions and additional two-hour embargo do not depend on actual exit. Simultaneous events stay together. Fit normalization on model training only. Require at least twenty events in each class in training and calibration; otherwise report insufficient data.

Models, fixed before run:

1. Laplace-smoothed training class frequencies (one pseudocount per class).
2. M5-only multinomial logistic regression.
3. M5-only MLP, ReLU hidden layers of eight and four units.
4. M5+HTF MLP with the same hidden layers and concatenated inputs. This is a feature-fusion baseline, not a multi-encoder attention network.

Train classifiers for eighty full-batch cross-entropy epochs, learning rate 0.03, L2 gradient coefficient 0.001, seed 42. Record initial/final training loss. No architecture or hyperparameter search. For each learned model choose a single temperature from `[0.5, 0.75, 1, 1.5, 2, 3]` using calibration log loss only; choose the first minimum in that order. Report raw and calibrated forecasts. A calibration fit alone does not establish reliable probabilities.

## Outcomes and limits

Report multiclass Brier score as mean sum of three squared errors (range 0–2), log loss, top-label ECE with ten fixed equal-width bins, classwise reliability counts, raw ambiguity rate and class proportions. ECE is descriptive and sample dependent. Predictive categorical entropy is not a validated epistemic uncertainty estimate.

For a hypothetical diagnostic policy only, select calibrated expected net R > 0, where expected net R is the probability-weighted vector of class-conditional **training** mean net returns. Report the identical fixed diagnostic on raw forecasts and the frequency baseline for comparison, without using it to choose a deployed policy. These returns already include assumed costs; do not subtract them again. The signed TIMEOUT mean may be positive or negative. This rough estimator is not a return head, candidate optimizer or verified EV lower bound. Record selected counts and realized event-level net R. Provide descriptive 95% calendar-block-bootstrap intervals for selected events at one- and seven-day durations, 1,000 draws, seed 42; report unavailable intervals explicitly. They do not correct historical multiple testing or establish an edge. Do not select models or thresholds using monthly evaluation results.

Persist source/code/protocol hashes, environment, settings, exclusions, boundaries, all model results and a report hash in the research record. Preserve prior reports. The operational decision remains `NO VALIDATED EDGE / NO TRADE` regardless of development metrics. Deployment requires a frozen candidate, a genuinely unused final period, all tried-model accounting/multiple-testing control, verified cash costs, ticks, execution/ONNX parity, robust uncertainty and demo forward evidence. More complex multi-encoder networks wait for that evidence.
