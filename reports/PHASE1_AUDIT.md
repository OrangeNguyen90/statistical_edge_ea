# Phase 1 source audit — 2026-11-18

## Evidence inspected

- Neighboring `ict_engine_ea` source: `Experts/ICTAutoTraderEA.mq5`, `Experts/EASmartRiskManagerPro.mq5`, `Include/MarketStructure.mqh`, `FVGDetector.mqh`, `OrderBlockDetector.mqh`, `LiquidityDetector.mqh`, `SMTDivergenceDetector.mqh`, `ICTTimeframeMapper.mqh`, `ICTDecisionEngine.mqh`, `RiskCalculator.mqh`, `ICTPositionRisk.mqh`, `ICTDecisionBridge.mqh`, `ICTBarSnapshot.mqh`.
- Its `docs/ICT_ARCHITECTURE.md`, `docs/FEATURE_MATRIX.md`, `docs/ICT_AUTO_TRADER.md` and `Tests/Reports/ICT_VERIFICATION.json`. That JSON is dated 2026-11-09 and says `MetaTraderRuntime: NotRun`, `MarketBacktest: NotRun`, `BrokerExecution: NotRun`. It is not evidence of the later 2026-11-17 source state.
- Neighboring `ict_autoea_profit/README.md` states that no market dataset is bundled. A search for Parquet and named EURUSD/XAUUSD M5/M15 CSVs in `E:/Project` found none. This does not rule out history inside a user's MT5 terminal.

## Module map

| Component | Old code observed | Decision for this project | Reason / required proof |
| --- | --- | --- | --- |
| Market structure, swing, BOS/MSS | `MarketStructure.mqh` uses confirmed right bars and `CopyRates(...,1,...)` | Reference; possible later port | Needs historical replay and Python/MQL5 event-time parity. |
| FVG and order block | `FVGDetector.mqh`, `OrderBlockDetector.mqh`, validators | Reference; write research definitions independently | Compile evidence is not measured expectancy; mitigation and non-repaint need replay. |
| IRL/ERL, liquidity sweep | `ICTRangeEngine.mqh`, `LiquidityDetector.mqh` | Reference | Need dataset, event timestamps and duplicate-opportunity policy. |
| SMT divergence | `SMTDivergenceDetector.mqh` and symbol correlation | Defer | Requires synchronized comparison symbols and broker history. |
| MTF mapping | `ICTTimeframeMapper.mqh`, `ICTBarSnapshot.mqh` | Reimplement as-of contract; candidate for parity fixtures | Current research needs exactly D1/H4/H1/M15/M5 and strict close times. |
| Decision / execution | `ICTDecisionEngine.mqh`, `ICTAutoTraderEA.mq5` calls `OrderSend` | Do not reuse for trading | Multiple old decision paths; no validated OOS edge or broker execution evidence. |
| Risk management | `RiskCalculator.mqh`, `RiskProtectionEA.mq5` via `EASmartRiskManagerPro.mq5` | Future versioned interface only | Avoid a second account-wide risk controller; broker lot/margin and 3% policy need tests. |
| Dashboard | `ICTDashboardPanel.mqh`, `ICTDecisionBridge.mqh` | Defer; visual pattern reference | Old terminal globals and chart scope are not a validated cross-EA contract. |
| Statistical probability / ML | No source-backed approved probability artifact found | Build after data screen | Must calibrate on unused chronological data and lock model version. |

No old file was changed or copied. This project currently contains its own exporter and Python research path. Compile of the exporter, actual data quality, MT5 parity and performance are **unverified**.

## Phase 1 acceptance

Independent repository structure: yes. Audit and architecture record: yes. Reproducible Python unit tests: see test run for the current revision. Validated market edge or deployable EA: no. Next evidence needed: actual broker exports, timezone and symbol specification, then a quality report and exploratory M5/M15 screen before choosing candidates.
