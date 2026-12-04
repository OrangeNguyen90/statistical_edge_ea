# ICT Statistical Edge EA — broker-data research

This independent project tests closed-bar price patterns on MT5 broker history. It contains **no trading EA or order-sending code**. The current decision is `NO VALIDATED EDGE / NO TRADE`. See [current project state](PROJECT_STATE.md) and [the experiment registry](EXPERIMENT_REGISTRY.md).

## Closed-bar entry adapter and ML contract

The [2026-12-04 implementation report](reports/ICT_ENTRY_IMPLEMENTATION_20261204.md)
records the completed Python portion of [ICT-ENTRY-001](docs/ICT_ENTRY_PROTOCOL.md).
The [entry adapter](src/ict_statistical_edge/entry.py) combines confirmed H4/H1
swings, latest H1 BOS, untouched M15 FVG, prior-day sweep and M5 trigger. It
exports 12 versioned structural features with availability and window hashes.
An actual fresh quote is required for research entry/stop/target geometry.
Every output has `execution_allowed=False`.

The [ML/DL compatibility gate](src/ict_statistical_edge/entry_model.py) binds
predictions to the exact candidate, schema, policy, model, chronological
training/calibration boundaries and full planned horizon. UP/DOWN/FLAT weights
cannot supply WIN/LOSS/TIMEOUT probabilities. No entry model has been trained
or connected, and this gate does not certify model skill or independent risk.

The fixed audit checked 256 timestamps on the preserved five broker exports:
196 passed data windows, 35 passed structure alignment, three passed BOS/FVG,
and zero passed every structural condition. These are sampled engineering
counts, not a backtest or a claim that no historical opportunities exist.
All 171 software tests passed; entry MQL parity remains unimplemented/unrun.

```powershell
$env:PYTHONPATH = 'src'
# Select a new output path; saved evidence cannot be overwritten.
& .venv/Scripts/python.exe -m ict_statistical_edge.entry_audit --data-dir datasets/Exness-MT5Trial6/EURUSD --output reports/generated/EURUSD_entry_audit_new.json
& .venv/Scripts/python.exe scripts/verify_entry_audit.py --report reports/generated/EURUSD_entry_audit_20261204.json --data-dir datasets/Exness-MT5Trial6/EURUSD
```

No new market training, broker backtest, MQL5 compilation, ONNX export or demo
forward validation ran in this upgrade. Earlier ML/DL negative results remain.

## Master upgrade: source qualification and causal context

The [master request audit](reports/MASTER_AUDIT_20261130.md) maps every requested
section to implemented evidence and missing gates. The new [CFTC importer](src/ict_statistical_edge/cot_data.py)
preserves raw CSV/TXT, separates Legacy/Disaggregated/TFF and futures/combined
scope, verifies hashes and blocks historical backdating. The [as-of contract](src/ict_statistical_edge/point_in_time.py)
handles revisions and exact ML/DL input schemas; [market context](src/ict_statistical_edge/market_context.py)
implements descriptive IPDA/ADR, synchronized strength, monthly seasonality
and DST-safe timestamp anchors. These features are not empirically validated
or automatically connected to the existing models.

See [sources](docs/DATA_SOURCE_REGISTRY.md), [formulas and ICT definitions](docs/ICT_MATHEMATICAL_SPEC.md),
[hypotheses and ML/DL integration](docs/HYPOTHESIS_REGISTRY.md), and the
[actual implementation result](reports/MASTER_IMPLEMENTATION_20261130.md).
The existing local CFTC TFF file has 107 financial market codes but is stale;
it does not provide a qualified commodity universe or historical entry features.

```powershell
$env:PYTHONPATH='src'
# Choose NEW output paths; existing raw snapshots/reports are never overwritten.
& .venv/Scripts/python.exe -m ict_statistical_edge.cot_data --source E:/Project/global_futures_oi/data/cfc/raw/FinFutYY.txt --output-dir datasets/reference/CFTC_TFF_new --family tff --scope futures_only
& .venv/Scripts/python.exe -m ict_statistical_edge.source_qualification --snapshot datasets/reference/CFTC_TFF_new --broker-dir datasets/Exness-MT5Trial6/EURUSD --output reports/generated/master_source_new.json
```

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

`mt5_export` reads broker rates and never sends orders. Its `--end` date is exclusive. Broker history access can be limited by the terminal's `Max. bars in chart` setting; check the source metadata rather than assuming the requested window is available. `MetaTrader5` is optional for analyzing existing CSVs. The alternative [MQL5 closed-bar exporter](mql5/Scripts/ExportClosedBars.mq5) compiled with zero errors/warnings on 2026-11-26; it was not run.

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

## M5 conditional probabilities and independent risk

The [2026-11-26 fixed experiment](reports/M5_CONDITIONAL_20261126.md) actually trained and evaluated three-way WIN/LOSS/TIMEOUT logistic and small neural classifiers on M5 with closed M15/H1/H4/D1 context. Separate chronological calibration, full-horizon purging and embargo are enforced. The frequency reference outperformed all learned variants on 19,978 development evaluation events; all learned diagnostic selections had negative mean net R. These are OHLC-policy outcomes and overlapping events, not tick-verified trades or an untouched holdout.

```powershell
$env:PYTHONPATH = 'src'
.venv/Scripts/python.exe -m ict_statistical_edge.conditional_experiment --data-dir datasets/Exness-MT5Trial6/EURUSD --output reports/generated/EURUSD_m5_conditional_new.json
```

The [protocol](docs/M5_CONDITIONAL_PROTOCOL.md) fixes data, parameters, calibration and diagnostics. The [research risk engine](docs/RISK_ENGINE.md) separately enforces risk budgets and restart-persistent halts; its execution permission is always false. No model inference or risk result authorizes sending an order.

The simulator now checks full planned horizon continuity before prices and purges full horizons at screen boundaries. Earlier screen reports retain historical results from their prior eligibility semantics. Summaries now expose unconditional `p_win`, `p_loss`, `p_timeout`; retained `p_tp_before_sl` aliases are explicitly conditional on reaching a barrier and exclude timeouts. See [the audit explanation](reports/M5_CONDITIONAL_20261126.md).

## Causal opportunity research and multi-source data

The [2026-11-30 implementation and test report](reports/IMPLEMENTATION_RESEARCH_20261130.md)
adds a schedule that reserves one complete two-hour opportunity before labeling.
Missing labels/context never free its reservation or substitute another signal.
The [registered protocol](docs/M5_EPISODE_PROTOCOL.md) compares matched frequency,
pattern/direction frequency and M5 logistic forecasts. An earlier development
gate must pass before the existing MLP can run. That gate failed: no new neural
training occurred. Of four monthly windows, February lacks a calibration class;
723 decisions in the other three windows were scored, with no validated edge.

The core [CSV reader](src/ict_statistical_edge/data.py) supports lazy iteration,
bounded-memory profiling and chunked SHA-256. Training/examples still use RAM.
The [ECB snapshot importer](src/ict_statistical_edge/reference_data.py) preserves
raw XML, hashes, UTC availability and source limitations. Current-vintage ECB
reference rates cannot enter this historical training run. No broker connection
is needed for these commands:

```powershell
$env:PYTHONPATH = 'src'
.venv/Scripts/python.exe -m ict_statistical_edge.opportunity_experiment --data-dir datasets/Exness-MT5Trial6/EURUSD --output reports/generated/EURUSD_m5_episode_new.json
.venv/Scripts/python.exe -m ict_statistical_edge.reference_data --output-dir datasets/reference/ECB_new
.venv/Scripts/python.exe scripts/verify_episode_report.py --report reports/generated/EURUSD_m5_episode_20261130.json --reference-snapshot datasets/reference/ECB_20261130_import
```

All output paths must be new. If an official XML has already been downloaded
with a certificate-verifying HTTPS client, use `--raw-file <existing.xml>` with
a new snapshot directory. Import availability starts now, and the manifest does
not claim observed HTTP headers or authenticated origin for a local file. Do
not disable TLS verification or infer historical availability from file dates.
See [the primary-source review](research/literature/FOUNDATIONS.md#web-review--2026-11-30)
for the applied methods and their limits.
