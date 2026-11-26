# ICT Statistical Edge EA — broker-data research

This independent project tests closed-bar price patterns on MT5 broker history. It contains **no trading EA or order-sending code**. The current decision is `NO VALIDATED EDGE / NO TRADE`.

## Current evidence

The read-only MT5 Python exporter collected EURUSD history from `Exness-MT5Trial6`, 2025-08-01 through 2026-10-30 UTC. Five UTC CSV files and source hashes are stored locally in `datasets/Exness-MT5Trial6/EURUSD/`. These files are ignored by Git. See [the phase 2–7 gate report](reports/PHASE2_TO_7_GATE.md), [quality profile](reports/generated/EURUSD_quality_profile.json), and [scenario comparison](reports/generated/EURUSD_scenarios.json).

Ten closed-bar pattern definitions were screened on M5 and M15, grouped by fully closed D1/H4/H1 direction (plus M15 for M5). Six fixed reward/risk targets, 1.5–5, and two cost sensitivity scenarios were evaluated on the chronological train and validation windows. A later audit found that the original simulator could read holdout bars for signals near the validation boundary before discarding their outcomes. No holdout performance groups were published, but the original holdout cannot be claimed to have been strictly sealed. The simulator now stops before reading prices in bars closing after that boundary. No validation group with at least 100 observations had positive mean net R in these screens. This does not prove that no possible market edge exists.

## Reproduce

Use Python 3.11+ on Windows for the optional MetaTrader5 bridge. The active terminal and account must be connected to the intended broker. No credentials are stored in this project.

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -e '.[mt5]'
$env:PYTHONPATH = 'src'
.venv/Scripts/python.exe -m unittest discover -s tests -v
.venv/Scripts/python.exe -m ict_statistical_edge.mt5_export --symbol EURUSD --start 2025-08-01 --end 2026-11-01 --output-dir datasets/Exness-MT5Trial6/EURUSD
.venv/Scripts/python.exe -m ict_statistical_edge.cli validate --data-dir datasets/Exness-MT5Trial6/EURUSD --symbol EURUSD --output reports/generated/EURUSD_quality.json
.venv/Scripts/python.exe -m ict_statistical_edge.quality_profile --data-dir datasets/Exness-MT5Trial6/EURUSD --symbol EURUSD --point 0.00001 --output reports/generated/EURUSD_quality_profile.json
.venv/Scripts/python.exe -m ict_statistical_edge.cli research --data-dir datasets/Exness-MT5Trial6/EURUSD --symbol EURUSD --point 0.00001 --slippage-points-each-side 2 --commission-r-round-turn 0.05 --stop-atr 1 --reward-risk 2 --horizon-bars 24 --output reports/generated/EURUSD_screen_rr2.json
```

`mt5_export` reads broker rates and never sends orders. Its `--end` date is exclusive. Broker history access can be limited by the terminal's `Max. bars in chart` setting; check the source metadata rather than assuming the requested window is available. `MetaTrader5` is optional for analyzing existing CSVs. The alternative [MQL5 closed-bar exporter](mql5/Scripts/ExportClosedBars.mq5) has not been compiled here.

The OHLC simulator enters at the next bar open, uses the broker's spread snapshot as a constant spread within each bar, excludes paths crossing missing candles and assigns an ambiguous stop/target bar to the stop. Slippage and commission values above are **research assumptions**, not verified broker charges. Do not use its output as a real-tick or live performance claim.

See [the source audit](reports/PHASE1_AUDIT.md), [architecture decision](docs/ADR-0001.md), and [research protocol](docs/RESEARCH_PROTOCOL.md).

## Exploratory machine learning

The fixed development-only experiment in [the ML protocol](docs/ML_EXPERIMENT_PROTOCOL.md) compares no trade, always taking an event, logistic regression and a small two-hidden-layer neural network. It uses only the old M15 training window for features and outcomes. These events overlap and do not represent a portfolio. Data after that window have previously been examined and cannot serve as an untouched final holdout.

The first exploratory run and its limitations are documented in [the ML/DL research report](reports/ML_DL_EXPLORATORY_20261119.md).

Install the optional NumPy dependency with `pip install -e ".[ml]"`, then run with a new report path:

```powershell
$env:PYTHONPATH = 'src'
.venv/Scripts/python.exe -m ict_statistical_edge.ml_experiment --source datasets/Exness-MT5Trial6/EURUSD/EURUSD_M15.csv --output reports/generated/EURUSD_ml_exploratory_new.json
```

The command refuses to overwrite an existing report. It loads and validates the full source CSV, but creates examples only from the closed-bar development prefix ending 2026-05-01 UTC. Its outcomes use assumed execution costs and OHLC fills. Block-bootstrap utilities are available separately for descriptive uncertainty; they do not correct multiple testing or establish a tradable edge.
