# ML/DL research roadmap — CZ feature integration

Date: 2026-12-07. Status: **registered proposal; execution NOT authorized by
this document**. Decision remains **NO VALIDATED EDGE / NO TRADE** and SIGNAL
ONLY. All previously inspected broker history is development data.

## What existing evidence says

- M5-COND-001 evaluated 19,978 historical development events. The learned
  variants underperformed the unconditional frequency reference; diagnostic
  selected net R was negative. These are not a basis for selecting a new model.
- M5-EPISODE-001 scored 723 development decisions. Logistic did not pass the
  frozen MLP progression gate; the proposed MLP was therefore NOT RUN. February
  was unavailable for scoring because calibration had no TIMEOUT examples.
- ICT-ENTRY-001 and SIGNAL-UNIFY-001 provide causal feature contracts and
  engineering audits, not outcome evidence. SIGNAL-UNIFY-001 MQL/Python strict
  golden comparison currently fails two signal record keys each way. Do not
  treat its features/signals as parity-approved model inputs.
- Current OHLC exports do not qualify bid/ask ticks, cash commission/swap,
  actual slippage, historical session/DST source availability or fill mechanics.
  The 2026-12-06 audit is therefore not an acceptable cost-aware ML label set.

## Recommendation: staged project integration, not architecture expansion

Treat this as one family of explicitly registered ablations. No candidate is
fit until the evidence gates below are met. First implement and test a
versioned point-in-time adapter that joins existing structural/entry packets
with CZ descriptors by event identity and UTC availability. Never use
`features.csv` as a training table without proving each row maps to a unique
candidate decision, its source bars end at the signal close, and no selected
zone/target uses future lifecycle state. Missing or stale inputs reject the
candidate; no silent imputation. Keep v1 entry features separate from CZ v1 so
the incremental contribution remains measurable.

### Candidate comparison, in order

1. **No-trade / class-frequency reference** and pattern/direction frequency.
2. **Existing logistic model** on the frozen entry schema.
3. **Single CZ ablation:** logistic on entry + predeclared CZ features; report
   entry-only and CZ-only as matched comparisons. Include one simple tree model
   only as a separately tracked candidate if dependency and sample gates pass.
4. **Small MLP** (existing NumPy implementation) only if a predeclared
   development progression gate passes. Keep parameter count and seed fixed.
5. **Temporal DL (GRU/LSTM/TCN/Transformer)** is deferred. Reconsider only with
   contiguous point-in-time sequences, materially more independent episodes,
   a strong simple baseline, and evidence the sequence cannot be summarized by
   tabular features. Do not add PyTorch/ONNX dependencies now.

No stacking, blending, threshold sweep, architecture search, post-hoc feature
selection or probability-to-trade conversion is in scope. Any feature, label,
calibration, seed or threshold variation is a distinct trial and must be
registered before execution. Retain every negative/failed/insufficient result.

## Required empirical protocol before first fit

1. **Data gate:** qualified historical bid/ask ticks or quote bars with exact
   UTC, broker, symbol, contract-size/tick-value and cash-cost provenance;
   spread, commission, swap and conservative slippage; explicit session/DST
   calendar and known gaps. Reconcile sample rows/hashes to raw immutable data.
2. **Candidate/label gate:** freeze one signal candidate policy and executable
   entry/SL/TP logic. Labels are WIN/LOSS/TIMEOUT with a fully specified horizon,
   barriers, quote side, intrabar tie-break and fees. Every feature must be
   available by signal close; quote-after-close fields may only describe
   execution, not prediction.
3. **Split gate:** reserve a truly future, untouched period before model or
   threshold inspection. Chronological train/calibration/test prefixes; purge
   each full planned horizon, embargo at least the horizon, group simultaneous
   events and preserve episode identity. Preprocessing/frequency/model fit use
   train only; calibration uses a later disjoint prefix; evaluation is last.
   Previously studied history cannot be called fresh holdout.
4. **Sample gate:** publish scheduled, eligible, excluded and per-class counts
   before fit. Require predeclared minimum independent episodes per class in
   train, calibration and evaluation, with block counts; sparse/absent classes
   yield INSUFFICIENT DATA, never synthetic oversampling presented as market
   evidence.
5. **Scoring gate:** compare matched examples against no-trade and frequency;
   report Brier, log loss, calibration/reliability, confusion by class,
   coverage, net expectancy after costs and block-bootstrap intervals. Correct
   for all registered comparisons; a better score alone is not tradability.
6. **Progression gate:** tabular complexity advances only if it improves both
   calibrated proper scores and net expectancy over the strongest simple
   baseline on the untouched period, with uncertainty intervals and minimum
   sample rules passed. Failure stops progression; no tuning on the test.
7. **Deployment gate:** independent candidate/model/schema/policy hash,
   Python/MQL feature and inference parity on immutable vectors, fail-closed
   missing/corrupt model behavior, independent persisted risk limits, and
   prospective demo-forward observation with execution reconciliation. No
   automatic mode before separate acceptance.

## Immediate work that is safe now

- Resolve and document SIGNAL-UNIFY-001 signal parity mismatch before treating
  its MQL signal outputs as a model interface.
- Add unit-only tests for CZ feature availability, schema hash, missing/extra
  feature rejection, causal prefix invariance and row identity joins. Artificial
  fixtures must be explicitly labeled software-only.
- Add an immutable feature-packet exporter with availability/code/input hashes
  only after candidate identity and event-level provenance are settled. Export
  is not training and must not produce inferred labels or probabilities.
- Re-audit data/cost readiness and report exact missing sources. If the data
  gate fails, stop at feature engineering; do not train a market model.

## Trial registration

`CZ-ML-ABLATION-001` is registered in [EXPERIMENT_REGISTRY](../EXPERIMENT_REGISTRY.md)
as **planned / not run**. Its model family, ablations and gates are fixed above.
No model, calibration, threshold, performance or broker backtest was executed
for this registration. A protocol amendment and registry update are required
before any future change to this trial; new unrelated hypotheses need new IDs.
