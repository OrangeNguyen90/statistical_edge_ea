# M5 conditional probability experiment — 2026-11-26

**NO VALIDATED EDGE / NO TRADE.** The completed fixed experiment found no improvement over training class frequencies from the tested logistic model or either small neural model. After the frozen calibration step, adding closed M15/H1/H4/D1 features worsened pooled log loss and Brier relative to the matched M5-only neural model. All learned-model diagnostic selections had negative pooled mean net R after assumed costs. This result applies to these fixed models, events and assumptions; it does not rule out other approaches.

## Evidence

The run used the unchanged five local Exness-MT5Trial6 EURUSD source CSVs and Python 3.12.8 / NumPy 2.5.5. It built features/labels only from bars closed by 2026-05-01 00:00 UTC. The full files were validated and their hashes checked against existing broker export metadata. Four expanding monthly evaluations cover January–April 2026, with fourteen preceding calendar days reserved for calibration and an additional two-hour embargo at train/calibration and calibration/evaluation boundaries. Entire planned horizons determine eligibility. All these dates have previously informed project research and are **development data**, not an untouched final holdout.

The [protocol](../docs/M5_CONDITIONAL_PROTOCOL.md) was recorded before the first new run. The [machine-readable result](generated/EURUSD_m5_conditional_20261126.json) records source/code hashes, parameters, preprocessing, all fold scores, reliability bins, calibration choices, exclusions and block intervals. Its SHA-256 is `bf3e154285b46f92f2d336e090b8a9b9bc8c018ab8e7dd71ec28daa29448de66`; protocol SHA-256 is `7ab79c0595f50cd6a5e3f6fe7ca4438426a8a2eb348d747524438382a4f24ed0`.

Of 55,525 visible M5 candles, the builder detected 47,314 pattern events. It excluded 937 for feature-lookback gaps, 21 for incomplete horizons and 1,106 for label-path gaps, leaving 45,250 labeled events. Missing HTF context excluded another 3,962 and stale context another 226, leaving 41,062 context-eligible events. All accepted events have historical gaps somewhere in the D1 bar-count window; no broker session calendar was inferred. Of these, 83 have ambiguous TP/SL candles resolved as stops by policy.

The four evaluation windows contain 19,978 events: 4,285 WIN, 15,190 LOSS and 503 TIMEOUT, including 54 ambiguous stops. These labels are OHLC-policy outcomes, not observed bid/ask tick first-touch results. Profitable timeouts retain their TIMEOUT label.

## Fixed comparison

Lower log loss and Brier are better. Brier is the mean **sum** of three class squared errors (range 0–2). All models use the same eligible evaluation population. Learned rows below use their calibration-only selected temperature; the complete report also retains raw forecasts.

| Forecast | Log loss | Multiclass Brier | Diagnostic events selected | Selected mean net R |
| --- | ---: | ---: | ---: | ---: |
| Training class frequencies | 0.6316 | 0.3754 | 0 | — |
| M5 logistic, calibrated | 0.6616 | 0.3798 | 200 | -0.1934 |
| M5 MLP, calibrated | 0.7098 | 0.4037 | 404 | -0.3892 |
| M5 + HTF MLP, calibrated | 0.7309 | 0.4176 | 2,954 | -0.3966 |

| Evaluation month | Training events | Calibration events | Evaluation events | Ambiguous stops |
| --- | ---: | ---: | ---: | ---: |
| January 2026 | 18,984 | 2,040 | 4,915 | 18 |
| February 2026 | 23,581 | 2,391 | 4,762 | 12 |
| March 2026 | 28,307 | 2,427 | 5,254 | 12 |
| April 2026 | 33,602 | 2,336 | 5,047 | 12 |

The frozen temperature grid selected 0.5 for logistic, 0.75 for the M5 MLP and 1.0 for the M5+HTF MLP in every fold. The probability baseline's low pooled ECE (0.0046) does not imply a profitable strategy. The neural models' training log losses decreased from their initial values, but this fixed eighty-epoch run does not establish convergence or optimized model quality.

Before calibration, HTF features slightly improved neural Brier from 0.4193 to 0.4176 while worsening log loss from 0.7297 to 0.7309. Both remain worse than the frequency reference. The raw ablation is mixed; it does not establish that HTF information has no value.

The hypothetical selection rule uses predicted net EV > 0 from probability-weighted, signed class-conditional **training** net returns. It is a rough diagnostic, not an optimizer, return head, EV lower bound or trading permission. Costs enter once. Observed mean R for selected events is distinct from the model's predicted EV.

| Calibrated diagnostic selection | 1-day block 95% interval, mean net R | 7-day block 95% interval, mean net R |
| --- | ---: | ---: |
| M5 logistic | [-0.4561, 0.0310] | [-0.2803, 0.0358] |
| M5 MLP | [-0.5454, -0.2211] | [-0.5365, -0.2372] |
| M5 + HTF MLP | [-0.4890, -0.3197] | [-0.4951, -0.3059] |

Intervals are descriptive fixed-calendar-block bootstrap results, 1,000 repetitions, seed 42. They are sensitive to dependence, sparse selections and block duration; they do not correct the history of attempted strategies. Simultaneous and overlapping events are not independently executable trades. No portfolio equity curve, portfolio Sharpe or live performance is inferred.

## Audit and engineering result

The inherited simulator previously stopped checking candle continuity after an early exit, and its screen split used actual exits rather than full planned horizons. Those rules could select outcomes differently near missing-data and split boundaries. The corrected simulator preflights full horizon continuity/cutoff before reading path prices; screens purge full horizons at both boundaries. Past reports are retained as historical results and were not silently recalculated. Their recorded population/counts may differ from a new run.

The old `p_tp_before_sl` field excluded timeouts. The summary now provides unconditional `p_win`, `p_loss`, `p_timeout` and explicitly labels the retained conditional legacy aliases. The new dataset/model uses the three-way contract directly and preserves raw ambiguity/status/provenance.

An independent [research risk engine](../docs/RISK_ENGINE.md) implements the specified default budgets, exact volume flooring, evidence rejection and persisted halts. Cross-review caught and fixed an omission of existing open exposure from the remaining daily/weekly/drawdown budgets. Unit fixtures verify software behavior, not broker parity or loss guarantees. Execution is always disabled in this module.

The existing [closed-bar exporter](../mql5/Scripts/ExportClosedBars.mq5) was compiled with local MetaEditor. Its [compiler log](generated/ExportClosedBars_compile_20261126.log) reports `0 errors, 0 warnings, 4829 ms elapsed, cpu='X64 Regular'`, and a local EX5 was generated. MetaEditor returned process code 1 despite that successful build log, so compiler evidence is based on the log and generated artifact. The script was not run. No trading EA, ONNX model, golden inference comparison or demo session was activated.

Final verification: all 82 unittests passed (9.578 seconds); editor diagnostics reported no errors. Additional checks matched current experiment code and protocol hashes to the saved run, confirmed identical evaluation populations and reliability-bin counts across models, verified mean probability sums and checked the compiler log/EX5. Test fixtures do not supply market evidence.

## Decision and next evidence

Do not advance this fixed candidate into automated trading or a larger neural architecture. Its frequency reference outperformed the learned forecasts and there is no positive validated net expectancy. Stop this trial without retrospective threshold/architecture tuning. A new hypothesis must be registered as another trial.

Before deployment can reopen, obtain verified account-currency cash costs and bid/ask ticks, define de-duplicated executable opportunities, freeze one candidate after development-only selection and account for all prior trials. Evaluate once on a genuinely unused final period, then require execution stress, robust uncertainty, Python/ONNX/MQL5 parity and demo forward evidence. The current research result leaves those gates unmet.

## Reproduce

From the project root, use a new output filename to preserve the original run:

```powershell
$env:PYTHONPATH = 'src'
& '.venv/Scripts/python.exe' -m unittest discover -s tests -v
& '.venv/Scripts/python.exe' -m ict_statistical_edge.conditional_experiment --data-dir datasets/Exness-MT5Trial6/EURUSD --output reports/generated/EURUSD_m5_conditional_reproduction.json
```

The command reads local CSVs only and refuses to overwrite an existing result. Sources remain local and Git-ignored; their hashes are recorded. No claim is made that a generalizable statistical edge or the full requested EA has been completed.
