# Project state — 2026-11-26

Decision: **NO VALIDATED EDGE / NO TRADE**. Research mode: **SIGNAL ONLY**. No order-sending code or deployed model is active. The full requested profitable/validated MT5 EA is not complete.

## Working implementation

- Existing source was preserved in local Git baseline commit `523e32f`. Keep the established `src/ict_statistical_edge` layout; see [ADR-0002](docs/ADR-0002.md).
- Five unchanged Exness-MT5Trial6 EURUSD broker CSVs cover 2025-08-01–2026-10-30, stored locally under `datasets/` and ignored by Git. They do not provide M1, bid/ask ticks, verified account costs or a fresh untouched holdout. Source metadata hashes were verified in the new run.
- Existing import/quality checks, causal patterns and research simulator remain. Audit fixes enforce complete planned horizons and explicit unconditional three-way frequencies. Historical outputs retain their original counts; do not mix them with corrected-screen results.
- New modules: `conditional_dataset.py`, `conditional_evaluation.py`, `conditional_experiment.py`, and independent `risk.py`. These provide real working research code, not a production signal/trading EA.
- New run [M5-COND-001](reports/M5_CONDITIONAL_20261126.md) completed: 41,062 context-eligible development events; 19,978 events in four monthly evaluation windows. The frequency reference outperformed all three learned variants; selected-event net returns were negative. No architecture/hyperparameter tuning followed the result.
- Default risk fractions, evidence gates, exact sizing and corrupt/missing-state rejection are implemented. Halts survive restarts and UTC period changes. Existing open/pending exposure is deducted from all projected budgets. Execution remains disabled even for an approved research size.
- Existing MQL5 export script compiled with zero errors/warnings. No exporter execution or MT5 account operation occurred. No ONNX model was exported or tested.

## Evidence locations and reproduction

- [Frozen M5 protocol](docs/M5_CONDITIONAL_PROTOCOL.md), [experiment registry](EXPERIMENT_REGISTRY.md), [research log](RESEARCH_LOG.md), [method references](research/literature/FOUNDATIONS.md), [risk contract](docs/RISK_ENGINE.md).
- Local full result: `reports/generated/EURUSD_m5_conditional_20261126.json`, SHA-256 `bf3e154285b46f92f2d336e090b8a9b9bc8c018ab8e7dd71ec28daa29448de66`. It retains protocol/source/code hashes, settings, all folds, exclusions and descriptive uncertainty.
- Python: `E:/Project/ict_statistical_edge_ea/.venv/Scripts/python.exe`, version 3.12.8; NumPy 2.5.5. Set `PYTHONPATH=src`.
- Test command: `.venv/Scripts/python.exe -m unittest discover -s tests -v`.
- Final verification: all 82 tests passed in 9.578 seconds; editor diagnostics found no errors. Saved experiment code/protocol hashes and pooled probability/reliability counts match the current implementation.
- Experiment command: `.venv/Scripts/python.exe -m ict_statistical_edge.conditional_experiment --data-dir datasets/Exness-MT5Trial6/EURUSD --output reports/generated/<new-name>.json`. Existing report paths are refused.

## Next evidence gate

1. Obtain verified broker cash commission/slippage assumptions, bid/ask tick history and a documented trading calendar; quantify OHLC label ambiguity and missing-path selection.
2. Define one new testable hypothesis and a nonoverlapping/executable opportunity policy before training. All historical periods are development data; preserve the trial universe and avoid final-period reuse.
3. Require stronger matched-baseline forecasts and robust net expectancy before a multi-encoder network, return/risk heads, broader benchmarks or model export. The fixed M5-COND-001 candidate failed that progression criterion.
4. A frozen candidate still needs an untouched final period, multiple-testing control, portfolio/execution backtests, cost/regime stress, validated uncertainty, ONNX runtime compatibility, Python/MQL5 golden tests and demo forward validation.
5. Only after those gates should BUY/SELL chart history, model registry promotion/rollback and automated demo execution be implemented. LIVE AUTO TRADING remains disabled.

Do not claim training/backtest/parity/forward work that is not explicitly recorded. Do not treat unit fixtures or the successful exporter compilation as a trading result.
