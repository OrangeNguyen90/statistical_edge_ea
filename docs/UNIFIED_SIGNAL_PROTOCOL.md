# SIGNAL-UNIFY-001 — registered 2026-12-06

Engineering integration, not a performance or model-training trial. Preserve
CZ-ENGINE-001 parameters and the existing negative ML/DL results. One observer
EA is the executable entry point. All outputs have execution_allowed=false.

## Source reuse

The source Smart EA defines ICT_SMART_ENGINE and includes Decision Support.
They are already variants of one implementation. Adapt the pure
ICTClosedZoneReaction predicate from ICTSignalResult.mqh (source snapshot and
hash recorded in the integration report), retaining its strict distal-edge,
directional-body, midpoint and pre-bar confirmation rules. Add exact candle
close validation. Reuse this project's causal confluence/structure/ML/risk
modules. Do not import the source's account operations or heuristic probability
path. This is selective source adaptation, not full source feature parity.

## Fixed descriptive signal policy

- M5/H1/D1 and M15/H4/D1 use 240 closed bars per tier, existing CZ definitions.
- HTF and MTF nonzero structure directions must agree. Only active aligned
  positive-width EXACT/NESTED intersections spanning at least two timeframes
  qualify. LEVEL/PROXIMITY are descriptive, never entry zones.
- Distance from last closed LTF close to an interval is
  max(lower-close, close-upper, 0). WATCH_BUY/WATCH_SELL requires distance
  <=0.25 LTF ATR14. This tolerance is an unvalidated engineering hypothesis.
- Choose smallest distance, then lexicographic confluence ID. This is a
  reproducibility tie-break, not an empirical quality ranking.
- FILTERED_BUY/FILTERED_SELL additionally requires LTF structure alignment,
  HTF/MTF swing anchors and all zone members confirmed by trigger OPEN,
  the source closed-zone reaction predicate, and an untaken HTF swing target
  strictly beyond the closed trigger price in the intended direction.
- This is a continuation-context reaction hypothesis. It does not assert
  reversal, sweep/displacement/MSS sequencing, Unicorn, or a filled entry.
- Selection/status is immutable per observed close in the journal. On restart
  a new journal is explicit; no historical decisions are reconstructed as live
  signals. Disconnections, stale inputs and journal errors suppress current
  signals. Historical drawings are labelled as such.
- Display signal stage separately from decision=NO TRADE. Quote-derived
  Entry/SL/TP, net RR, score, probability, CI, sample size and EV remain N/A.
  An OHLC reference zone/target is not an executable price plan.
- No risk-controller duplication and no optional order mode. The existing
  independent research risk and model compatibility gates remain unchanged.

## Fixed audit and acceptance

Complete the already registered CZ-ENGINE-001 audit: 64 evenly spaced closed
timestamps on each of M5/M15 over the preserved EURUSD exports, including
insufficient-history and gap cases. Add descriptive signal outputs under this
protocol. Verify broker metadata/source hashes before and after; save code,
protocol, input and output hashes; refuse overwrites. Export zone/confluence
features, observations and UTC-normalized MQL vectors. No labels, simulated
quotes, returns, model fitting or threshold selection after observing counts.

Run focused causal/invalid-input/BUY-SELL symmetry/reaction regression tests
and the full existing unittest suite. Compile EA and verifier when available.
Actual MQL execution and strict comparison of frames/zones/signals is distinct
from compilation. Record any unrun runtime/chart checks explicitly. A matching
engineering sample cannot prove profitability, a fresh holdout, or all-path
parity. Keep synthetic fixtures exclusively in software tests.

## Next research gate

Freeze candidate/label/cost definitions on qualified bid/ask data and a newly
registered period; retain full planned-horizon purging and simultaneous events.
Compare no-trade, frequency, individual FVG/OB/OTE and logistic baselines,
then a separately registered tree/MLP ablation. New sequence DL (GRU/LSTM/TCN/
Transformer) and ONNX remain blocked pending baseline improvement, independent
calibration and positive net-cost out-of-sample evidence. Previously examined
history remains development. No empirical rank or win probability is supplied.
