# M5-EPISODE-001 — frozen development protocol

Registered 2026-11-30, before running the new schedule or inspecting its results.
Decision remains **NO VALIDATED EDGE / NO TRADE**, **SIGNAL ONLY**.

## Hypothesis and trial universe

Test whether a causal schedule that reserves one complete two-hour opportunity
at a time yields useful three-way forecasts from the existing M5 features.
This changes the observation policy, not the stop, target, feature set or costs.
It is motivated by the overlapping observations in M5-COND-001; it is not a
claim that removing overlap creates an edge. All history remains development.

There are two registered forecast candidates: Laplace-smoothed frequency by
pattern/direction and M5 logistic regression. Global class frequency is the
reference. One existing MLP with M5+HTF features is conditionally registered,
but may run only if the separate preliminary gate below passes. Raw and
temperature-calibrated learned outputs are retained as separate comparisons.
There is no search over scheduling, architecture, feature or policy thresholds.

## Causal schedule and label availability

- Use the unchanged local Exness-MT5Trial6 EURUSD M5/M15/H1/H4/D1 exports and
  verify all file SHA-256 values against the original source metadata.
- Use closed bars through 2026-05-01T00:00:00Z only for examples. Earlier work
  has examined this history. No fresh final holdout is designated.
- Scan M5 candles chronologically. Require 20 contiguous past candles and
  positive ATR. At each eligible close, order simultaneous signals by the
  existing `PATTERNS` tuple, then direction -1 before +1. Select the first.
- Reserve [signal close, signal close + 120 minutes) regardless of realized
  exit, class, future path completeness, future spread or HTF eligibility.
  Ignore all intervening signals. Do not reset the reservation at fold edges.
- Build labels separately with the unchanged conservative simulator: point
  0.00001, observed execution-bar spread, 2 slippage points per side, 0.05 R
  assumed round-trip commission, stop 1 ATR, reward/risk 2, horizon 24 M5 bars.
- Match scheduled identities to eligible conditional labels. Unlabelable or
  missing-context scheduled decisions remain exclusions and still reserve their
  interval. Never replace them with another signal after inspecting labels.
- Record scheduled/labeled/excluded counts and a hash of ordered identities.
  Labels describe an OHLC simulation, not verified executable fills.

## Chronological partitions and progression gate

First evaluate a preliminary window [2025-11-01, 2025-12-01) UTC. For each
window, reserve the preceding 14 days for temperature calibration, embargo
2 hours, and purge each full planned 2-hour label horizon. Scaling, class
means, frequencies and model fitting use training only. No event group crosses
partitions. The MLP progression gate uses this preliminary window only:

1. calibrated M5 logistic log loss AND Brier must each be at least 1% below
   the better of the global and pattern/direction frequency references;
2. at least 100 selected decisions with predicted net EV > 0;
3. positive realized mean net R for those selected preliminary decisions.

These fixed screening criteria are necessary research conditions, not a test
of statistical significance, verified costs, or authorization to deploy.
Fail or insufficient data means record MLP as NOT RUN. Do not override the
gate using later results. No architecture or training dependency is added on
failure. The existing NumPy MLP software tests may run regardless.

Then report four monthly development windows [2026-01-01, 2026-05-01), using
the same train/calibrate/purge rules. Models: global frequency, pattern/direction
frequency, M5 logistic, and gated existing M5+HTF MLP only if allowed above.
Keep 80 full-batch epochs, learning rate 0.03, seed 42, existing L2 gradient
0.001, hidden layers [8,4], temperatures [0.5,0.75,1,1.5,2,3]. Require at least
one example per class in training and calibration; insufficient folds stay
unavailable. Keep 1/7-day descriptive block intervals (1,000 replicates).

Pre-execution feasibility amendment: the already completed M5-COND-001 has only
55–64 TIMEOUT examples among 2,040–2,427 overlapping calibration events.
Two-hour reservations reduce the 14-day population to at most 168 decisions.
The initial minimum of 20 per class would prevent a meaningful software run.
The minimum is reduced to one before this trial's first schedule or fit; sparse
class/calibration counts MUST be disclosed and cannot establish reliability.

Report forecast scores on matched opportunities, train-only scalers and
temperatures, ambiguity counts, all-event and EV-selected simulated mean R.
No tuning, final-period selection, profit guarantee or promotion follows.

## Multi-source and scale work

ECB daily reference rates are a separately acquired information-only snapshot.
Availability defaults to actual completed retrieval time for every record;
observation dates and approximate publication schedules cannot establish a
historical vintage. They MUST NOT enter this historical training trial. Record
requested/resolved URL, bytes, SHA-256, UTC retrieval and observed date range.
Missing/invalid/hash-mismatched snapshots fail closed. No weekend fill or
substitution for broker bid/ask prices is allowed.

Implement and verify bounded-memory CSV iteration/profiling and chunked hashing
on the real local files. State observed row counts and measured memory; do not
call this a billion-row or distributed benchmark. Model construction and fitting
still hold the development examples in RAM. Large-scale training, tick storage,
release-vintage macro features, verified cash costs, untouched evaluation,
execution parity and demo-forward evidence remain later gates.
