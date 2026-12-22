# Project state — 2026-12-07

Decision: **NO VALIDATED EDGE / NO TRADE**. Research mode: **SIGNAL ONLY**. No order-sending code or deployed model is active. The full requested profitable/validated MT5 EA is not complete.

## SIGNAL-UNIFY-001 / CZ-ENGINE-001 continuation — 2026-12-07

- The unified observer, Python signal/audit modules, MQL core, guide, fixed
  protocol, and 128-point broker-history audit are present in the working tree.
  The audit is engineering-only on previously examined data: 88 BLOCKED, 38
  NO_TRADE, one WATCH_BUY and one WATCH_SELL; no labels or outcomes were made.
- Historical full unittest log records **193 passed**. MetaEditor logs report
  zero errors/warnings for the observer, verifier and MQL regression script.
- An actual verifier CSV exists in the isolated runtime (28,008 data records;
  28,009 lines including header). The registered strict comparison was run on
  2026-12-07 and FAILED: expected/actual key sets differ by two records each.
  No value-level parity claim is permitted until the two missing/extra keys are
  identified and resolved or explicitly explained without relaxing the contract.
- Runtime log shows that the portable terminal synchronized a demo account and
  logged trading enabled. No order/fill evidence was found; nevertheless the
  run was not offline as intended and is not a clean isolated-runtime acceptance.
  Do not repeat with inherited terminal configuration. Prepare a genuinely
  offline test runtime before any rerun.
- No market model training, performance backtest, ONNX, prospective demo
  forward validation or profitability evidence ran. Next gate: diagnose the
  two golden-record differences, then rerun only in a verified offline runtime;
  retain actual logs and output hashes. SIGNAL ONLY / NO TRADE remains in force.
- Registered `CZ-ML-ABLATION-001` as a future, not-run research family. Its
  staged baselines, CZ ablation, MLP progression gate and DL deferral are
  described in `docs/ML_DL_RESEARCH_ROADMAP_20261207.md`. Qualified quotes/costs
  and signal parity are prerequisites; no additional fitting was performed.

## CZ-ENGINE-001 resumed implementation checkpoint — 2026-12-04

- Resumed from the paused state. Preserved the working-tree implementation
  before edits in ignored `runtime/snapshots/confluence_resume_20261204/`;
  the tracked diff patch SHA-256 is recorded in the snapshot directory.
- Corrected two test expectations to match the registered contract: overlap
  coefficient is intersection/minimum interval width (1/3 for the fixture),
  and M5→M15→H1 is a valid distinct ascending custom mapping.
- Focused command `.venv/Scripts/python.exe -m unittest discover -s tests -p
  test_confluence.py -v`: **9 passed**. Full command
  `.venv/Scripts/python.exe -m unittest discover -s tests -v`: **180 passed**.
- MetaEditor compiled the integrated `ICT_MTF_Observer.mq5` with **0 errors,
  0 warnings**. Log: ignored
  `runtime/verification/ICT_MTF_Observer_confluence_20261204.log`.
- The fixed 128-observation broker-data audit and immutable MQL golden inputs
  were not built. MQL execution and Python/MQL parity remain unrun. Observer
  chart behavior has not been visually inspected in MT5. Therefore this is
  partial software verification, not a complete engineering acceptance.
- No labels, fits, backtests, fills, or performance claims were produced.
  Decision remains **NO VALIDATED EDGE / NO TRADE**, SIGNAL ONLY. Next gate:
  implement the registered audit/golden build, preserve its immutable outputs,
  execute the MQL verifier in an isolated MT5 runtime, and compare actual MQL
  outputs to Python expectations.

## ICT-ENTRY-001 Python implementation and engineering audit (2026-12-04)

- Completed the registered Python structural adapter, 12-feature causal packet,
  candidate/ML contract gate, immutable audit CLI and saved-result replay verifier.
  See [implementation and evidence](reports/ICT_ENTRY_IMPLEMENTATION_20261204.md).
  This extends the master-request work through the latest registered entry
  contract; no newer original text attachment was available in this turn.
- Clean inherited HEAD `6b11c11` preserved in
  `runtime/snapshots/inherited_upgrade_20261204.bundle`, SHA-256
  `8ea296bebec03b291a5c6f8758e19a5d36cdb554dedbdc3d39c1932a5d9806fc`.
  All seven preserved source-adapter snapshot hashes still match their manifest.
  Audit clarification `ba9cf49` precedes implementation `9f66f2b` and execution.
- Audit: 256 fixed timestamps from 2025-08-01T00:05:00Z through
  2026-10-30T21:00:00Z; all five broker hashes and 134,431 rows verified.
  196 data-window passes, 35 aligned structures, three BOS/FVG passes, one
  discount/premium pass, zero complete structural passes. Retained all rejection
  reasons. No quotes, labels or outcomes synthesized; no parameters retuned.
- Saved JSON `reports/generated/EURUSD_entry_audit_20261204.json`, SHA-256
  `f93870c16e9c4c580be428221de4cb78eac3a1bceb23812530828c869a0555e8`.
  Arithmetic/hash verification and deterministic replay returned MATCH for all
  256 cases. Replay shares the implementation, not an independent algorithm.
- Final full unittest: **171 passed in 10.306 seconds, exit 0**; 30 new tests.
  Editor diagnostics clear on changed Python files. The first focused run had
  one erroneous SELL fixture assertion (mirroring swaps swing highs/lows),
  corrected before the successful run; no production rule was relaxed.
- Existing unit tests exercise small ML/MLP fits on artificial data only.
  No new market model training/inference, broker backtest, MQL5 compilation,
  entry Python/MQL golden comparison, ONNX export or demo/live operation ran.
  The entry adapter is Python-only; the existing MQL observer is unchanged.
- Next gate: separately register feasibility/collection with real quotes,
  qualified session/DST and bid/ask cost evidence; freeze candidate labels,
  chronological splits and matched baselines before any new fit. The sampled
  zero count does not prove zero opportunities over the full history. Baseline
  improvement and net-cost evidence must precede additional deep architecture.

## MTF-RUNTIME-001 engineering implementation (2026-12-02)

- Completed the closed-bar Python observer, MQL5 observer EA and UTC-normalized
  golden-vector runner under the existing `src/ict_statistical_edge` layout.
  Signal masks reuse the ten existing detectors. The EA accepts SIGNAL ONLY;
  auto modes fail initialization and the source contains no order-send path.
- Verified the inherited MTF snapshot bundle at
  `runtime/snapshots/inherited_mtf_20261201.bundle` (HEAD `e9f72af`).
- The installed MetaEditor compiled `ICT_MTF_Observer.mq5` and
  `VerifyMTFObserver.mq5`: each reported 0 errors and 0 warnings. Compile logs
  are in ignored `runtime/verification/`.
- Built 256 evenly spaced observations from the five existing EURUSD broker
  exports: 1,280 frame cases, 1,270 valid Python expectations. The immutable
  output is in ignored `runtime/verification/mtf_golden_20261202/`; source CSV
  hashes and code hashes are recorded in `expected.json`. `vectors.csv` SHA-256:
  `748d92f5932fd12192fe97fb391b0185426fc9300e7faaea095a0912e1b6b1ef`.
- Final full suite: 141 tests passed in 7.970 seconds. New synthetic tests cover
  closed-prefix/runtime guards and parity-file integrity; fixtures are software
  checks only. `git diff --check` passed.
- The compiled script was not run in an isolated MT5 terminal. No Python/MQL5
  golden comparison, Strategy Tester/backtest, training, demo observation or
  account operation ran. Python expected vectors are not MQL execution evidence.
  The observer remains engineering-only; **NO VALIDATED EDGE / NO TRADE** and
  live/demo auto trading remain disabled.
- Next evidence gate: run the compiled verifier in an isolated MT5 runtime,
  retain the actual MQL output and execution provenance, and compare it with the
  immutable vectors. Then separately review UTC offset handling and prospective
  demo observation. Do not change the research decision based on compilation.

## Latest implementation and evidence

### Master-request upgrade (latest, 2026-11-30)

- Completed [repository/request audit](reports/MASTER_AUDIT_20261130.md) and
  [source/context implementation report](reports/MASTER_IMPLEMENTATION_20261130.md).
  Registered MASTER-DATA-001 in `8f92a29` before implementation/execution.
- Added immutable CFTC snapshots and three-family/two-scope parsing, as-of
  revisions, staleness and exact ML/DL feature contracts; descriptive COT/OI,
  IPDA/ADR, synchronized strength, monthly seasonality and DST anchor functions.
  Source qualification is executable; new features are not wired into old models.
- Actual local TFF import: 3,625 reports, 107 financial market codes, 18,125
  group observations / 535 series, 2026-01-06–2026-10-13. Availability begins
  2026-11-30T08:16:16.000441Z. All 2,140 window checks fail 14-day staleness.
  No historical backdating, commodity-ranking result or new model fit.
- Final full suite: **128 tests passed, 7.978 seconds, exit 0**. Editor diagnostics
  clear. Existing M5-EPISODE saved-result verifier still passes; five original
  broker hashes and 134,431 rows reconciled. New source/context functions are
  software-tested, not evidence of forecast value.
- [Source registry](docs/DATA_SOURCE_REGISTRY.md), [mathematical definitions](docs/ICT_MATHEMATICAL_SPEC.md)
  and [hypotheses/ML-DL gates](docs/HYPOTHESIS_REGISTRY.md) distinguish implemented
  behavior from deferred work. No new MQL5 compile, ONNX, golden comparison,
  broker backtest, demo or live action ran. Full master-request EA remains incomplete.
- Latest JSON: `reports/generated/master_source_qualification_20261130_v2.json`,
  SHA-256 `c64ade8b22a344bf5a6424d8860e018d454ade7a89f0686c2a4b60d13eb69511`.
  Git baseline bundle: `runtime/snapshots/inherited_master_20261130.bundle`
  contains history through `965eced`. Original attachment and raw data preserved.

### Earlier 2026-11-30 episode evidence (retained)

- Completed [M5-EPISODE-001 and its implementation/test report](reports/IMPLEMENTATION_RESEARCH_20261130.md). The causal schedule reserves full two-hour intervals before labels/context are inspected: 2,231 scheduled decisions, 1,953 label/context matches, 278 retained exclusions.
- The separate preliminary development gate failed all four criteria. No new neural/PyTorch training ran. The later monthly comparison scored 723 decisions in January/March/April 2026; February's 223 decisions were unavailable for model scoring because calibration had no TIMEOUT examples. Calibrated logistic Brier 0.391809 versus global frequency 0.375716; 26 EV-selected decisions averaged -0.537763 assumed net R. Keep the negative result; all dates remain development.
- Extended CSV iteration, bounded-memory profiling and chunked hashing; verified 134,431 original broker rows and unchanged hashes. M5 scan peak was 60,460 Python-tracked bytes, not total process/training memory. Feature/label construction and fitting still use RAM; no distributed or billion-row result is claimed.
- Acquired actual ECB XML through certificate-verifying Windows HTTPS after Python socket/certificate failures. Imported 7,146 daily USD/EUR reference observations, 1999-01-04–2026-11-27. Availability starts at actual import 2026-11-30T03:02:22.091085Z. No ECB values entered historical training. The local-import manifest records missing HTTP headers/resolved URL rather than inventing provenance.
- [Primary-source review](research/literature/FOUNDATIONS.md#web-review--2026-11-30) covers scikit-learn, ECB, Guo et al., Grinsztajn et al., versioned PyTorch documentation and MQL5. Documentation/abstracts are not FX performance evidence; the blocked SSRN page was excluded.
- Final full suite: **100 tests passed in 7.117 seconds**. Saved-result verification independently reconciled pooled arithmetic/counts and checked code/protocol/input hashes plus ECB as-of boundaries. See [the verifier](scripts/verify_episode_report.py). Editor diagnostics on the changed production modules found no errors.
- Inherited history through `c04d4fe` was snapshotted before editing in ignored `runtime/snapshots/inherited_20261130.bundle`. Protocol commits `cca954c` and `8f13c8e` precede execution; implementation commit `5980c3b` precedes the broker run. No publication, deployment or account operation occurred.
- Latest local JSON: `reports/generated/EURUSD_m5_episode_20261130.json`, SHA-256 `d0c86e829c7b273cb8a4e9da091276abbaa4f8ccfbc1f5a52de123a19bc7711c`. Reproduce with a **new** output path using `.venv/Scripts/python.exe -m ict_statistical_edge.opportunity_experiment --data-dir datasets/Exness-MT5Trial6/EURUSD --output reports/generated/<new-name>.json` and `PYTHONPATH=src`.

## Inherited working implementation through 2026-11-26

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
- Prior-session verification at `c04d4fe`: all 82 tests passed in 9.578 seconds; editor diagnostics found no errors. Saved M5-COND-001 hashes matched that implementation. Historical reports retain those hashes; do not claim their code hashes match subsequent source changes.
- Experiment command: `.venv/Scripts/python.exe -m ict_statistical_edge.conditional_experiment --data-dir datasets/Exness-MT5Trial6/EURUSD --output reports/generated/<new-name>.json`. Existing report paths are refused.

## Next evidence gate

1. Obtain verified broker cash commission/slippage assumptions, bid/ask tick history and a documented trading calendar; quantify OHLC label ambiguity and missing-path selection.
2. The registered nonoverlapping opportunity hypothesis has now been tested and rejected for progression. Do not tune its evaluated months. Any new hypothesis/model/feature/policy needs separate registration; a genuinely prospective period and source-vintage contract still need to be established before collection/evaluation.
3. Require stronger matched-baseline forecasts and robust net expectancy before a multi-encoder network, return/risk heads, broader benchmarks or model export. Both M5-COND-001 and the M5-EPISODE-001 preliminary gate failed progression. Sparse calibration classes and missing paths remain material limits.
4. A frozen candidate still needs an untouched final period, multiple-testing control, portfolio/execution backtests, cost/regime stress, validated uncertainty, ONNX runtime compatibility, Python/MQL5 golden tests and demo forward validation.
5. Only after those gates should BUY/SELL chart history, model registry promotion/rollback and automated demo execution be implemented. LIVE AUTO TRADING remains disabled.

Do not claim training/backtest/parity/forward work that is not explicitly recorded. Do not treat unit fixtures or the successful exporter compilation as a trading result.

2026-12-22 ENGINE-REF-001: [commands, hashes and limits](reports/ENGINE_REF_001.md). Display proxy only; 8 focused / 193 full passed, EA and test compiled clean, MQL runtime pending. No market trial. Next: tick/cost verification and parity. SIGNAL ONLY / NO TRADE.

2026-12-22 TESTER-001 [commands and limits](docs/TESTER_001.md): isolated tester code only, final EA/script 0 errors 0 warnings; 2 focused / 195 total Python passed. No market run. Next isolated MQL runtime and verified broker costs. NO TRADE.

2026-12-22 ACCOUNT-001: [commands, hashes, limitations and operation](docs/ACCOUNT_001.md). Explicit opt-in DEMO_AUTO / LIVE_AUTO code, separate from tester, default SIGNAL_ONLY. No accounts activated. Auto, Tester and ledger test compiled 0 errors/0 warnings after fixing Tester loss declaration. 6 static boundary checks and 199 full Python tests passed. No MQL runtime, training, parity, market test or deployment. NO VALIDATED EDGE / NO TRADE; next: verified costs, isolated execution/recovery and demo forward validation.
