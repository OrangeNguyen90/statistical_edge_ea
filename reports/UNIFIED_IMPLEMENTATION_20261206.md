# SIGNAL-UNIFY-001 implementation and verification

Date: 2026-12-06, continued 2026-12-07. Scope is software integration and
engineering audit only. Decision remains **NO VALIDATED EDGE / NO TRADE**;
runtime mode remains **SIGNAL ONLY**.

## Implemented

- One MQL5 observer entry point with shared signal core and confluence display;
  Python unified signal implementation, immutable audit builder, tests and
  operator guide are retained in the project tree.
- The registered policy is in [UNIFIED_SIGNAL_PROTOCOL](../docs/UNIFIED_SIGNAL_PROTOCOL.md).
  WATCH/FILTERED are descriptive closed-bar hypotheses, not order instructions.
- Fixed audit artifacts are under the ignored `reports/generated/` output
  location. The 128 observations comprise 88 BLOCKED, 38 NO_TRADE, one
  WATCH_BUY and one WATCH_SELL. They use previously examined EURUSD broker
  history, are not a holdout, and are not performance estimates.

## Verification actually performed

- Existing full test log:
  `runtime/verification/unified_full_tests_20261206.log` — **193 tests passed**.
- MetaEditor logs for EA, verifier and MQL regression script report **0 errors,
  0 warnings**. Compilation does not imply runtime parity.
- MQL verifier output exists at
  `runtime/verification/mt5_confluence_20261206/MQL5/Files/confluence_actual_unattended.csv`
  (28,008 records plus header). The strict registered comparison was run with:

  ```powershell
  $env:PYTHONPATH='src'
  .venv/Scripts/python.exe -m ict_statistical_edge.confluence_audit verify `
    --directory reports/generated/confluence_unified_20261206_v2 `
    --actual runtime/verification/mt5_confluence_20261206/MQL5/Files/confluence_actual_unattended.csv
  ```

  It **failed** with `record set mismatch: missing=2, extra=2`. The two
  expected-only keys are SIGNAL records for `M5_82812` and `M5_79855`, each with
  a nonempty selected `zone_id`; corresponding actual MQL SIGNAL records have
  an empty `id`. This points to a signal-selection behavior difference, not
  merely CSV serialization. Compare state/reason/geometry to locate the exact
  divergence. Comparator strictness must not be relaxed to force a match.

## Runtime incident and limitations

Although the attempt used a portable runtime directory, its log records
terminal synchronization with MetaQuotes demo and “trading has been enabled.”
No order/fill evidence was observed, but the run was not network-isolated and
does not meet the intended clean offline-runtime gate. Do not repeat using
inherited terminal configuration; establish and verify offline isolation
before another launch. This report does not assert zero account-side activity
beyond the inspected runtime log.

No predictive market training, performance backtest, fresh holdout, ONNX export,
prospective demo-forward test, order operation, or profitability validation was
performed. Chart rendering has not been accepted. Missing protocol components
and unverified session/DST, SMT, spread/tick costs and synchronized multi-market
data remain open gates. The exported OHLC reference zone/target is not a fill or
execution plan. Keep all live/automated trading disabled.

## Next gate

1. Compare all fields for SIGNAL rows `M5_82812` and `M5_79855`; trace why
   Python selects a zone while MQL returns an empty zone ID. Keep original
   vectors and actual CSV immutable.
2. Add a regression only after root cause is established. Rerun the strict
   comparator without tolerance/schema changes, using a verified offline MT5
   runtime and retaining terminal provenance.
3. Update this report with exact commands and hashes after that run. Until then,
   parity status is **FAILED / unresolved**, and project decision remains
   **NO VALIDATED EDGE / NO TRADE**.
