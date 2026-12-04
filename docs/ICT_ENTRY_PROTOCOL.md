# ICT-ENTRY-001 — registered engineering contract, 2026-12-02

This is a source-derived, SIGNAL ONLY entry-condition adapter, not a performance
trial or authorization to trade. Inherited target HEAD `25411d0` was snapshotted
in `runtime/snapshots/inherited_entry_20261202.bundle` (SHA-256
`9ff52855dddcef91ef963da9c78838190d30ca4908f4889f096906abf198fc46`).
Current working copies of seven referenced source files from the dirty sibling
`ict_engine_ea` repository are preserved in
`runtime/snapshots/engine_entry_20261202/`, with a SHA-256 manifest. Do not edit
that sibling or substitute its HEAD for its working-file provenance.

## Frozen conditions

- Fixed roles: H4 context, H1 structure (120 observed closed bars each), M15
  setup (80 contiguous closed bars), M5 trigger (21 contiguous closed bars),
  D1 prior session (one completed fixed 24-hour broker candle). Inputs are UTC
  normalized. H4/H1 historical gaps are disclosed, not filled. Session/DST
  qualification remains a gate; fixed offsets are not historical DST inference.
- Strict confirmed swings use two left and two right closed bars, requiring
  two highs and two lows. H4/H1 HH+HL or LH+LL must agree; latest H1 BOS is
  required by default. Equality does not confirm a swing, BOS or trigger.
- H1 volatility is the simple mean of the latest 14 true ranges (15 bars).
  This intentionally differs from the source's platform iATR smoothing.
- Choose the newest untouched M15 three-candle FVG **in the aligned direction**
  with size at least 0.05 H1 ATR. A later overlap, full fill or close through
  the far edge rejects that gap. Search older matching untouched gaps; do not
  let an opposite-direction gap hide one. All lifecycle evidence is closed M15
  OHLC only, not proof of a tick-level first touch.
- Gap midpoint must be in H1 swing discount for BUY or premium for SELL.
- The latest closed M5 candle must strictly sweep and reclaim the appropriate
  prior D1 level, and close strictly beyond the preceding M5 high/low. A candle
  sweeping BOTH sides is ambiguous and rejected. The same D1 levels, available
  by the trigger candle's OPEN, supply both sweep and target; no midnight switch.
- Quote timestamp must be between signal and observation, age <=10 seconds;
  observe within 120 seconds after M5 close. Positive finite bid/ask, point and
  tick size required; spread ceiling default 30 points. Executable side must
  lie inside the gap. Stop is beyond the correct sweep extreme/gap by one tick,
  rounded outwards; target is the H1/prior-D1 extreme rounded conservatively.
  Gross price RR >=2 and broker stop/freeze distance checks are necessary only;
  they do not certify fees, fills, net expectancy, margin or position sizing.
- Record source availability, structural evidence, conditions, rejection reason
  and an immutable policy identity. All outputs have execution_allowed=False.
  Existing observer and risk contracts remain; no order-sending path is added.

## ML/DL boundary

Do not load source UP/DOWN/FLAT weights as TP/SL/TIMEOUT probabilities. Export
an exact, versioned structural feature schema for future registered ML and
neural fits. Existing weights have different schemas/targets and are incompatible.
Any future prediction must bind candidate, policy, schema, model, full horizon,
class order, training/calibration cutoffs, source hashes and feature availability.
Missing or incompatible predictions abstain; neither models nor scores override
structural or independent persisted risk gates. No newly fitted model, blend,
threshold tuning, ONNX export or complex architecture is approved by this work.

## Validation and next empirical gate

Run artificial-fixture tests for both directions, future unread suffixes,
confirmation availability, midnight prior-session selection, gap lifecycle,
ambiguous dual sweep, quote freshness, tick geometry and nonfinite/config inputs.
Run full existing unittest and compile MQL counterparts if possible. Compilation
is separate from actual Python/MQL golden execution and broker backtesting.

No historical outcome run is planned here. Retain all previous negative studies.
Before fitting on this new schema, freeze costs/ticks/calendar, candidate and
full planned label horizon, purged chronological training/calibration/evaluation
windows, sample minima, trial budget and baseline comparisons in a separate
empirical registration. Compare frequency/logistic then a single tabular model;
only supported OOS improvement permits a small MLP or later temporal fusion.
All already inspected history is development data. Prospective unseen evidence,
execution/risk parity and demo forward validation remain required before auto.

## Implementation clarification and engineering audit — 2026-12-04

Registered before implementation/execution, continuing registration `6b11c11`.
This does not introduce a performance trial or change the frozen thresholds.
At equality the gap midpoint may equal H1 equilibrium (as in the preserved
source); BOS, swing and sweep/reclaim comparisons remain strict. A trigger
crossing both prior-day extremes is rejected even if its close reclaims only
one side. Targets use max(H1 high, prior-day high) for BUY and min(H1 low,
prior-day low) for SELL, matching the preserved source. Stop/freeze distances
are checked against the exit-side quote (bid for BUY, ask for SELL).

Closed-bar source digests identify the actual selected windows; input-file
hashes are recorded separately. Feature availability ends at the M5 close.
Quotes after the close are execution observations, not backdated ML features.
The v1 feature packet is structural only: direction, H1 ATR/close, H1 range/ATR,
gap width/ATR, gap displacement from equilibrium/ATR, gap age in seconds,
trigger range/ATR, signed trigger body/ATR, prior-day range/ATR, signed sweep
depth/ATR, H1 gap count and H4 gap count. No learned weights are compatible
until an independently registered model binds this exact schema and policy.

Run one fixed engineering audit on 256 evenly spaced M5 close timestamps from
the existing five EURUSD CSVs. Check metadata hashes first; retain every sampled
timestamp and reason, source-window hashes, code/protocol hashes and UTC bounds.
No ticks or quotes are synthesized. Report structural pass/rejection counts;
without an actual quote, executable geometry and probabilities are unavailable.
No outcome labels, fit, P&L, threshold search or final holdout evaluation is
part of this audit. Preserve immutable JSON at a new path. Python-only results
do not establish MQL5 parity; an entry counterpart remains a separate gate.
