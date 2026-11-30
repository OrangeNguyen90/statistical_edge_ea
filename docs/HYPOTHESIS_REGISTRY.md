# Research hypothesis registry and ML/DL integration gates

Current decision: NO VALIDATED EDGE / NO TRADE. See the actual executed-trial
[registry](../EXPERIMENT_REGISTRY.md). The proposals below are **not executed
trials and not frozen performance protocols**. Freezing them requires an exact
dataset/vintage manifest, chronological windows, costs, candidates, metrics,
minimum sample requirements and stopping rules before inspecting outcomes.

## Candidate hypotheses

| ID | Falsifiable question | Required comparison / source | Present gate |
| --- | --- | --- | --- |
| H-SEASON-01 | Do prior-year monthly statistics add forecast value beyond lagged momentum/volatility? | Same opportunities and costs, base vs +seasonality; 5/10/15/20 year windows are separate variants | Monthly descriptive software tested; no qualified long-term commodity data |
| H-COT-01 | Does positioning add value conditional on price/volatility? | Base vs +net/OI/index, separate Legacy/Disaggregated/TFF; no direct M5 entry rule | Local TFF imported but stale, historical availability unavailable |
| H-OI-01 | Do joint price/OI changes improve forecasts after roll controls? | Separate daily contract OI and weekly aggregate COT; price-only control | Daily exchange OI and contract mapping absent |
| H-IPDA-01 | Do 20/40/60/80 observed-session ranges add more than conventional range/momentum? | Matched features/opportunities; calendar-quarter variants separately registered | Software tests only; real source/calendar qualification pending |
| H-SMT-01 | Does causal swing divergence help beyond synchronized returns/correlation? | Compare with lagged returns, signed correlation and missing-counterpart controls | DXY/paired prices and swing engine pending |
| H-PD-01 | Does confirmed PD lifecycle add value over simple FVG/range? | Base vs confirmed OB/IFVG/BPR/retests; no double-counted confluence | Only inherited FVG detector exists; lifecycle pending |
| H-NEWS-01 | Does news context improve net returns after cost stress? | Pre-release forecast and actual release vintage; no revised-data leakage | Historical news vintage/spread/ticks absent |
| H-TREE-01 | Can one frozen tree baseline beat frequency/logistic? | Matched chronology/candidates/costs/calibration; a separate registration for RF/XGBoost/LightGBM/CatBoost | Not run; dependency installation not evidence |
| H-NEURAL-01 | Does a small registered MLP add value over the strongest simple baseline? | Same features, training/call budget, epochs/seeds and scoring population | Earlier MLP trials negative; latest gate rejected; no new fit |
| H-FUSION-01 | Do heterogeneous temporal branches add value beyond a matched tabular model? | Same information/availability, ablate each branch, control parameter count/trial budget | Blocked by missing source vintages and insufficient baseline evidence |
| H-ENSEMBLE-01 | Does a fixed blend or temporal stacking improve proper scores/net expectancy? | Weights learned only from purged chronological out-of-fold training predictions | Not run; no evaluation-label weights |

Each horizon, RR target, feature group, threshold, architecture, seed selection
and calibration search must be counted. Negative and unavailable runs remain
visible. No conditional retry on evaluated months to find a favorable result.

## Concrete pipeline and existing integration boundary

```text
Raw broker / source snapshots + hashes
  -> identity, units, calendar and vintage qualification
  -> observations available by signal_time
  -> causal feature calculations + provenance
  -> exact feature_vector schema (finite, no future/missing/extra columns)
  -> registered chronological dataset / planned-horizon labels
  -> training-only scaler and estimator
  -> later calibration-only temperature / Platt / isotonic
  -> later evaluation, matched baselines, uncertainty and cost stress
  -> independent evidence + risk checks -> SIGNAL ONLY
```

Implemented bridge:

```python
from datetime import timedelta
from ict_statistical_edge.cot_data import positioning_feature_packet
from ict_statistical_edge.point_in_time import feature_vector

# records/key/signal_time must come from a qualified source, not a fixture.
packet = positioning_feature_packet(records, key, signal_time,
                                    window=52, max_age=timedelta(days=14))
# frozen_schema belongs to the registered model manifest, never inferred anew
# from the incoming data at runtime. Any schema difference is rejected.
x = feature_vector(packet, frozen_schema, signal_time)
```

This bridge produces a validated research input; it **does not** connect new
macro features to the existing trained models or certify raw source truth.
Current conditional evaluator explicitly recognizes M5/HTF provenance only.
It must be extended under a separately frozen empirical protocol before any
joint macro/intraday training. Loading a new vector into old weights is invalid.
No model persistence/ONNX export is added in this phase.

## Comparison sequence and fusion design

1. No trade and always-event references, training class frequencies, grouped
   frequency, then regularized logistic with the same eligible population.
2. Register one tabular tree baseline, fixed budget and calibration protocol;
   preserve other libraries as optional. Do not train four libraries and retain
   just the best result without counting their trials.
3. Only after supported OOS improvement and executable costs, compare the small
   MLP already implemented. Deep learning is a hypothesis, not a requirement
   to override a failed evidence gate. Existing NumPy MLP has two hidden layers
   (8,4); it is not LSTM/GRU/TCN/Transformer/TFT.
4. If complementary information supports it, register a five-branch model:
   macro (COT/OI/seasonality/intermarket), HTF (MN1/W1/D1/H4 and confirmed PD),
   intraday (H1/M15/M5; M1 only when justified), event (known calendar/release)
   and execution (available spread/volatility, never future realized slippage).
   Each branch receives availability-aware values and masks. Masks are
   explicit, trained inputs; missing essential sources force abstention.
   Use causal sequence windows and asynchronous release joins. Start with a
   small fusion MLP; compare sequences only under a separately counted trial.
5. Output three-way outcome probabilities tied to a fixed candidate policy;
   return/drawdown/quantile heads need separately defined targets and horizons.
   Multiple RR targets share a candidate identifier, not a generic win rate.
   Softmax entropy is not epistemic uncertainty. Ensemble disagreement or
   prediction intervals need independent calibration/coverage evidence.

## Statistical acceptance and execution boundary

- Preprocessing and fitting use earlier training only. Hyperparameters require
  nested chronological selection. Calibration uses a later, disjoint prefix.
  Purge the **planned full horizon**, apply declared embargo and keep all
  simultaneous/correlated events together as specified by the protocol.
- Primary forecasts: three-class Brier and log loss, classwise reliability with
  counts; compare on identical opportunities. Include missing/rejected cohorts,
  not only scored rows. Sparse TIMEOUT calibration is a failure condition.
- Net performance: executable entry/stop/target policy, spread/slippage/fees
  once, ambiguous OHLC scenarios retained, nonoverlapping or explicit portfolio
  accounting. Do not label cumulative overlapping event returns as equity.
- Confidence: dependence-aware resampling of chronological blocks; report
  sensitivity to block length and selection. Define the entire tested family
  before multiplicity control (for example Holm-adjusted valid p-values).
  Unadjusted bootstrap bounds or a good ECE are insufficient acceptance.
- Test regimes/cross-markets/cost stress under predeclared partitions and
  adequate sample criteria. Once a candidate is frozen, designate a prospective
  unseen period before collection/evaluation; all previous history is development.
- Model selection is distinct from deployment. ONNX shape/opset/runtime tests,
  Python/MQL5 golden comparisons, execution parity, risk-state restart tests,
  broker demo forward validation and explicit future live authorization remain
  required. No profitable or capital-preserving outcome is guaranteed.

PostgreSQL/Parquet support is an optional storage decision, not a replacement
for source vintages. PyTorch/GPU/distributed training are deferred until dataset
size and valid experiments justify them. The current descriptive calculations
and parsers use standard library only; existing NumPy ML remains optional.
