# Exploratory ML and deep-learning research — 2026-11-19

## Finding

**NO VALIDATED EDGE / NO TRADE.** The fixed M15 development experiment found no evidence that its logistic model or small neural network offers a useful trading edge. At the prespecified 0.5 threshold, the models selected only 15 and 22 of 6,522 eligible evaluation events respectively. Both had worse pooled Brier scores than the constant-probability baseline and negative mean net R on selected events. These counts are too small and dependent for a reliable conclusion about the selected trades. The experiment does not rule out other models, thresholds, markets or cost assumptions.

## Scope and design

The [fixed protocol](../docs/ML_EXPERIMENT_PROTOCOL.md) uses EURUSD M15 broker OHLC up to 2026-05-01 00:00 UTC, before the original train cutoff. Four monthly expanding-window evaluations cover January–April 2026. This is development data and has been studied before: it is not an independent final evaluation. Each candidate pattern is an event; simultaneous and overlapping events are not independent trades or an executable portfolio.

The label is whether simulated net R is positive after a fixed 1 ATR stop, 2R target, maximum 24 bars, spread snapshots, assumed two-point slippage each side and 0.05R commission. All features are computed from the signal bar and earlier closed bars. Full future horizons must be present and continuous to enter the dataset; feature scaling is fit independently in each training fold, and the full label horizon must fit before each fold boundary. Excluding incomplete paths is retrospective and can change the population of events. The MLP has two hidden ReLU layers of 8 and 4 units and was trained with fixed settings; it is not an LSTM or Transformer. A synthetic convergence test uses different settings and does not establish convergence or model quality in this experiment.

The builder found 16,139 pattern events in the visible prefix; 729 were excluded for lookback gaps, 20 for an incomplete horizon, and 783 for gaps within the full horizon, leaving 14,607 labeled events. The 6,522 evaluation events are a subset; the rest are used as training events or excluded around fold boundaries. The 1,878 positive labels among evaluation events represent 28.8%, not an independent win-rate estimate.

## Results

Pooled Brier score is weighted by the number of eligible events in each fold; lower is better. Net R is averaged over selected events and already includes the assumed costs. The always-take baseline uses each fold's training positive fraction as its constant probability; the no-trade baseline has zero selections, so selected-event mean and Brier score do not apply.

| Model | Events selected | Pooled Brier score | Mean net R of selected events |
| --- | ---: | ---: | ---: |
| No trade | 0 | — | — |
| Always take event / constant probability | 6,522 | 0.2051 | −0.2717 |
| Logistic regression, threshold 0.5 | 15 | 0.2179 | −0.2684 |
| Two-hidden-layer neural network, threshold 0.5 | 22 | 0.2140 | −0.3972 |

| 2026 test month | Eligible events | Always-take mean net R | Logistic selections | Neural-network selections |
| --- | ---: | ---: | ---: | ---: |
| January | 1,579 | −0.2447 | 0 | 6 |
| February | 1,549 | −0.3276 | 0 | 8 |
| March | 1,708 | −0.1509 | 15 | 4 |
| April | 1,686 | −0.3679 | 0 | 4 |

The threshold was fixed before the run and is neither calibrated nor optimized for reward/risk and costs. Changing it after seeing these results would be a new trial, not a validation. Brier scores measure probability accuracy, not trading profitability. The much smaller selected samples and overlapping events prevent interpreting a favorable subset or single month as evidence of edge. No block-bootstrap interval or multiple-testing correction has been applied to these results.

The [machine-readable report](./generated/EURUSD_ml_exploratory_20261119.json) records source and code hashes, environment, assumptions, exclusions and per-fold metrics. The full CSV is loaded and validated, but features and labels are generated only from the development prefix. No final holdout performance was produced in this experiment.

## Research implications

ML can model nonlinear relationships, but performance shown in research on other instruments and horizons does not transfer automatically to EURUSD M15. Gu, Kelly and Xiu study machine learning for equity risk premia, not this broker-specific intraday task. Sullivan, Timmermann and White show why evaluating a winner without accounting for the searched rules can overstate evidence. Leakage can enter through timestamps, labels, preprocessing, threshold selection or repeated comparisons; the fixed expanding windows and train-only scaling address specific pathways, not every source of bias. See the primary references in the [protocol](../docs/ML_EXPERIMENT_PROTOCOL.md).

Next research should obtain longer independent broker history, real ticks and actual commission/spread conditions; define a de-duplication and portfolio execution rule; freeze the hypothesis, all trials and cost models; use nested time-ordered selection and calibration if tuning is introduced; and assess time-block uncertainty across plausible block durations. A separately acquired fresh holdout, tick-based Python/MT5 parity and demo forward testing remain necessary before considering execution. The included block-bootstrap utility is an experimental descriptive tool, not a correction for multiple testing or a replacement for these gates.
