# MTF-RUNTIME-001 — engineering verification, registered 2026-12-01

Inherited clean HEAD: `e9f72af`. Snapshot:
`runtime/snapshots/inherited_mtf_20261201.bundle` (verified Git bundle).

This work ports the existing ten closed-bar candidate detectors into an MT5
observer EA. It registers software behavior, not a new predictive trial.
No fitted weights, alignment filter, probability threshold, selection return,
or profitability experiment is introduced. All existing history remains
development data. Default EURUSD configuration: M5 with M15/H1/H4/D1 context.

## Frozen behavior

- Observe one symbol per EA instance, independent of the chart timeframe.
  Base and four context timeframes must be distinct, ascending, supported
  fixed intervals. Decisions use the latest fully closed base candle.
- Require 21 contiguous base candles, matching the existing detector lookback.
  Each context uses 20 observed closed candles; direction is last-ten versus
  last-twenty close mean. Disclose historical context gaps; never fill them.
- Reject missing, non-finite, invalid, unordered or overlapping bars, missing
  spreads, stale latest bars, invalid UTC conversion and invalid configuration.
  Context age must be strictly less than its interval. Observe a decision
  within 120 seconds of base close; this operational freshness limit is not
  an empirically tuned trade-selection threshold.
- Future/current unclosed OHLC must remain unread. Record exact source closes,
  observation UTC, candidate mask, context directions/gaps and block reasons.
  Ten patterns map to two bits each in existing PATTERNS order: buy then sell.
- MQL5 bar time is broker wall-clock time. Require an explicitly verified
  fixed offset for the current observation; do not infer historical DST from
  today's offset. The offline golden input uses normalized UTC epoch seconds.
- SIGNAL ONLY is the only implemented mode. Any requested auto mode fails
  initialization. No broker order API, account mutation or automatic activation.
  Restart may repeat an observation in a new log; logs are not an order ledger.

## Verification and acceptance

Run baseline/full unittest, focused closed-prefix/future-invariance, boundary,
missing-path, invalid configuration and parity-file integrity tests. Compile
EA and golden script with installed MetaEditor if available. Generate golden
vectors from unchanged real broker exports with source/code hashes, compare
actual MQL output only if that runtime can be run in an isolated environment.
Never report generated Python expectations as an executed MQL comparison.

No new market training or broker execution backtest is planned. Compilation,
golden execution, prospective demo observation and profitability evidence are
separate statuses. Auto trading still requires verified costs/ticks/calendar,
a separately registered candidate beating baselines out of sample, execution
and risk parity, untouched prospective evidence and demo forward validation.
