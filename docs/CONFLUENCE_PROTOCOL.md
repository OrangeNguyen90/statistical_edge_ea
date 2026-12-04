# CZ-ENGINE-001 engineering contract

Registered 2026-12-04 before implementation or data execution. Request attachment
SHA-256 `d185c5294c51dc4e82c6ec6e28861c3568f88b6371ea929f82197493c3f7c245`.
Inherited clean HEAD `86cc58e`, preserved in
`runtime/snapshots/inherited_confluence_20261204.bundle` (SHA-256
`5d09943e3e55b361a5b8e12731bb76f7c1b1107e8980c1328d5f2ca93bc549b9`).

## Fixed implementation scope

Integrate into the existing MQL5 observer EA, not a second trading EA. Implement
the same pure zone calculations in Python/MQL5. SIGNAL ONLY; no order API,
model fit, guessed probability or risk bypass. Existing entry policy/weights
remain unchanged. New zones are a separate versioned research schema.

Priority mappings: M5/H1/D1 and M15/H4/D1. Custom mappings must be distinct,
ascending and drawn from M5/M15/H1/H4/D1. W1/MN1 and unavailable frames fail
explicitly. Use 240 observed closed bars per frame, strict 2+2 swings, 120-bar
structure lookback, 60-frame-period wall-clock lifetime after confirmation.
M5/M15 internal gaps fail; H1/H4/D1 gaps are disclosed. Missing/stale data
blocks the confluence display, never leaves old zones presented as current.

All definitions below are **Quantitative Definition / Research Hypothesis**,
not claims of canonical ICT rules or observed institutional orders.

- FVG: bullish L_i > H_(i-2), bearish H_i < L_(i-2); width >=0.05 lagged
  ATR14 (bars i-14..i-1; prior close included); confirmed at i close.
- Displacement: directional body >=1.0 lagged ATR14, directional close location
  >=0.75 of bar range. Strict close crosses a previously confirmed swing level;
  swing must be known at the displacement bar OPEN.
- OB: nearest opposing candle among previous 10, full wick range, only if that
  displacement/break and same-direction FVG confirm together. Reject an OB
  already closed through before confirmation. Confirm on break/FVG close,
  never draw a tradable block retrospectively at its origin candle.
- OTE: latest strict HH+HL or LH+LL structure; latest low must precede latest
  high for bullish, high precedes low for bearish. Frozen confirmed pair gives
  [H-.79R,H-.62R] or [L+.62R,L+.79R]. EQ and 70.5% are reference levels.
  Replacing anchors creates another ID, not revised historical bounds.
- IFVG: opposing close through a confirmed FVG distal edge creates an opposite
  zone at that close. Breaker: OB failure additionally requires contemporaneous
  opposite confirmed structural break. Neither implies a validated Unicorn.
- BPR: positive intersection of two opposite FVGs; later one gives direction
  and confirmation. Earlier FVG must have existed by that point and not expired;
  its invalidation does not erase the historical imbalance. No recursive BPR.
- Liquidity levels: latest confirmed swing high/low as OHLC proxies, tracked
  taken by a later strict extreme breach. Not actual order-book liquidity.

Lifecycle begins WAITING_RETEST after closed confirmation. Only later closed
bars update: boundary touch (depth 0), partial penetration, full fill, opposing
close invalidation; invalidation has priority over full fill on the same bar.
Touch count counts outside-to-overlap transitions. First-touch, full-fill,
invalidation and expiry availability timestamps are retained; terminal invalid
or expired zones never revive. Fully filled zones may later invalidate, but
never return to active candidates. Gaps through distal bounds invalidate even
without an OHLC overlap. Expiry uses elapsed UTC seconds, not unseen bar counts.

## Confluence and context

For simultaneous active same-direction zones, compute global intersection,
IoU using actual interval union length, overlap coefficient, separation/ATR,
width/ATR and containment. Positive intersection is EXACT or NESTED; equality
is LEVEL; separated intervals within 0.10 ATR are PROXIMITY only (no invented
intersection); beyond that NONE. Include pairwise observations and OB/FVG/OTE
triple intersections; connected pair chains are not common intersections.
Use distinct source IDs/event groups to disclose dependence; never add multiple
points for OB/FVG/displacement from one move or interpret count as probability.

Track HTF/MTF structural direction and LTF context separately from intervals.
Report missing SMT, source-qualified temporal/news context and model evidence
as N/A. Proposed 20/20/20/10/15/10/5 quality weights are an optional research
function only: all seven explicit group inputs required, missing => unavailable,
no automatic reweighting, no scoring threshold for orders. No empirical rank.

## Evidence and verification

Run synthetic software tests for bullish/bearish geometry, point contacts,
proximity, non-pairwise intersections, chronology, frozen anchors, lifecycle,
source dependencies, future unread suffixes, data gaps and invalid inputs.
Run full existing unittest and compile the integrated EA and pure-vector
verification script if available. Compilation is not MQL execution/parity.

One fixed engineering audit: 64 evenly spaced close timestamps each on M5 and
M15 from existing EURUSD exports, with source metadata hashes verified. Retain
all blocked cases, snapshots, source/code/protocol hashes and feature rows for
zones/confluences. No outcome labels, fills, training, backtest or parameter
search. Generated JSON/CSV stay ignored and immutable. Build real-data golden
inputs/expected values for MQL execution; never substitute Python output for
actual MQL output. Preserve all prior negative studies.

Full requested acceptance still requires qualified costs/ticks/calendar and
multi-market sources, registered ablations/baselines, new out-of-sample tests,
MQL parity and demo forward evidence. No data or performance results invented
to complete deliverables that depend on these missing gates.
