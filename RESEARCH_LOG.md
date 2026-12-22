# Research log

## 2026-12-07 — CZ-ML-ABLATION-001 preregistration (not run)

- Reviewed existing logistic/NumPy MLP evaluation and evidence gates. Retained
  prior negative development results: M5-COND-001 learned models underperformed
  frequency and selected net R was negative; M5-EPISODE-001 failed its frozen
  MLP progression gate, so its MLP was NOT RUN.
- Registered a staged point-in-time CZ feature ablation family in
  `docs/ML_DL_RESEARCH_ROADMAP_20261207.md` before any model execution. Compare
  no-trade/frequency, existing logistic, entry-only/CZ-only/combined logistic;
  consider a simple tree separately and MLP only after the fixed gate. Temporal
  DL remains deferred pending data, independent episodes and simple-baseline
  evidence. No model, label, calibration, threshold, P&L or backtest was run.
- Data gates remain unmet: qualified bid/ask and cash-cost histories, verified
  session/DST availability, and a fresh untouched future evaluation period.
  Existing history remains development; the confluence audit is not a label set.
- Next: resolve SIGNAL-UNIFY-001 parity and, if still useful, build causal
  feature-packet software tests/export with hashes. Reassess quote/cost
  availability before proposing any empirical fit. Decision: NO VALIDATED EDGE /
  NO TRADE; SIGNAL ONLY.

## 2026-12-07 — SIGNAL-UNIFY-001 parity diagnosis checkpoint

- Continued from the interrupted 2026-12-06 implementation. Existing build
  artifacts contain a 128-observation engineering audit: BLOCKED 88, NO_TRADE
  38, WATCH_BUY 1, WATCH_SELL 1. The previously examined EURUSD development
  exports were used; no outcomes, fills, labels or model results were inferred.
- Existing log `runtime/verification/unified_full_tests_20261206.log` records
  193 passing tests. MetaEditor logs record 0 errors/0 warnings for the EA,
  verifier and MQL unit script. These are software/compile checks only.
- Ran `.venv/Scripts/python.exe -m ict_statistical_edge.confluence_audit verify
  --directory reports/generated/confluence_unified_20261206_v2 --actual
  runtime/verification/mt5_confluence_20261206/MQL5/Files/confluence_actual_unattended.csv`.
  It failed closed with `record set mismatch: missing=2, extra=2`; do not claim
  MQL/Python parity. The actual file contains 28,008 records, plus header.
- Runtime terminal log shows successful synchronization to MetaQuotes demo and
  “trading has been enabled.” No order/fill was observed, but this invalidates
  the assumption that the run was offline. Do not reuse inherited account
  configuration; next runtime attempt must prove network isolation first.
- No model training, broker performance backtest, ONNX, or prospective demo
  forward test ran. Decision remains **NO VALIDATED EDGE / NO TRADE** and
  **SIGNAL ONLY**. Next: inspect exact expected-only/actual-only keys, correct
  only a demonstrated implementation defect (never weaken comparator), then
  consider parity rerun in a verified offline terminal.

## 2026-12-04 — CZ-ENGINE-001 resumed software verification

- Resumed from the recorded pause without altering broker exports or prior
  reports. Snapshotted the pre-edit tracked diff and four new confluence files
  under ignored `runtime/snapshots/confluence_resume_20261204/`.
- The focused `test_confluence.py` run exposed two remaining fixture
  expectation errors. Updated the overlap coefficient expectation to 1/3 and
  changed the invalid custom mapping case; the protocol permits the tested
  ascending M5/M15/H1 mapping. Focused suite passed 9 tests.
- Full `.venv/Scripts/python.exe -m unittest discover -s tests -v` passed 180
  tests. Existing fixture model fits are software checks only.
- MetaEditor compiled `mql5/Experts/ICT_MTF_Observer.mq5` with 0 errors and 0
  warnings; output is in ignored
  `runtime/verification/ICT_MTF_Observer_confluence_20261204.log`.
- Did not build the fixed 64 M5 + 64 M15 broker-data audit or MQL golden input,
  visually inspect chart objects, run the MQL verifier, or perform parity.
  No model training, outcome labeling, backtest, or account operation ran.
  The confluence implementation remains partially verified and research-only.

## 2026-12-04 — CZ-ENGINE-001 paused checkpoint

- User requested stopping and saving the current point for later continuation.
  Protocol registration remains `c944615`; inherited bundle and attachment
  hashes are recorded in `docs/CONFLUENCE_PROTOCOL.md`.
- On resume, found partially implemented Python zone calculations/tests and
  MQL5 zone/display/observer changes in the workspace. Preserved all current
  files. Added synthetic tests for geometry, lifecycle, mappings, score
  availability and unclosed-suffix invariance. The first focused run had three
  assertion failures (test expectations); two expectations were edited after
  that run, but tests were not rerun.
- No fixed broker-data audit, full suite, compile, MQL execution or parity run
  was performed in this continuation. No labels, fills, training, backtest or
  market-performance conclusion was generated. Working-tree changes remain
  uncommitted. Next action: inspect full diffs, validate tests and EA integration,
  then complete the registered 128-observation engineering audit and compile.
  See [checkpoint](PROJECT_STATE.md#cz-engine-001-checkpoint--paused-2026-12-04).

## 2026-12-04 — ICT-ENTRY-001 Python adapter and fixed engineering audit

- Continued the master request through the inherited registered entry contract.
  Read README, state, source/request audit, protocols, local research foundations
  and preserved source adapter/structure/FVG files. No new original text
  attachment was present; requested its path optionally while continuing the
  registered work. No new external literature review is claimed.
- Clean baseline `6b11c113278bea7658fcdec0a4d90ed583329b73`; ran
  `git bundle create runtime/snapshots/inherited_upgrade_20261204.bundle --all`
  and `git bundle verify runtime/snapshots/inherited_upgrade_20261204.bundle`.
  Bundle SHA-256 `8ea296bebec03b291a5c6f8758e19a5d36cdb554dedbdc3d39c1932a5d9806fc`.
  Checked seven source snapshot files against their preserved SHA-256 manifest;
  all match. No sibling repository, raw export or prior result changed.
- Configured existing Python 3.12.8 virtualenv; no dependencies installed.
  With `PYTHONPATH=src`, baseline
  `.venv/Scripts/python.exe -m unittest discover -s tests -q` passed 141 in
  11.344s. Existing CLI collision tests intentionally print parser errors and
  pass; these are not experiment failures.
- Committed audit/formula clarification as `ba9cf49` before implementation or
  data execution. Initial Git writes failed with sandbox index-lock permission;
  approved escalation enabled local commits, without publishing.
- Implemented closed-prefix entry logic, strict swings/BOS, directional active
  FVG, D1-at-trigger-open sweep, quote age/tick geometry and immutable evidence.
  Structural ML features exclude later quotes; candidate binding attaches
  WIN/LOSS/TIMEOUT, source/model/preprocessor/calibrator identities, complete
  horizons and separate chronological cutoffs. Execution always remains false.
- Focused command with `PYTHONPATH=src;tests`:
  `.venv/Scripts/python.exe -m unittest test_entry test_entry_model test_entry_audit -v`
  passed 29 in 0.690s before the audit. An earlier 25-test run failed only the
  SELL-mirrored fixture's high-confirmation assertion; corrected expected index.
  Full suite then passed 170 in 8.814s. Verified implementation committed as
  `9f66f2b` before the broker audit.
- Ran exactly (with `PYTHONPATH=src`)
  `.venv/Scripts/python.exe -m ict_statistical_edge.entry_audit --data-dir datasets/Exness-MT5Trial6/EURUSD --output reports/generated/EURUSD_entry_audit_20261204.json`.
  256 evenly spaced timestamps; 196 closed-window passes, 35 aligned structures,
  three BOS/FVG passes, one discount/premium pass, zero complete structure passes.
  Retained 60 data-window rejections, 158 unaligned, three unconfirmed,
  32 awaiting BOS, two outside discount/premium, one awaiting prior-day sweep.
  No post-result tuning. Counts are not an exhaustive scan or performance trial.
- Added saved-result verifier and tamper tests. Focused
  `.venv/Scripts/python.exe -m unittest test_entry_audit -v` passed four in 0.693s.
  Ran `.venv/Scripts/python.exe scripts/verify_entry_audit.py --report reports/generated/EURUSD_entry_audit_20261204.json --data-dir datasets/Exness-MT5Trial6/EURUSD`:
  MATCH, 256 cases, five unchanged source files, 134,431 rows. Validates saved
  arithmetic/identities and repeats the same adapter; not independent algorithm
  or economic validation. Original JSON hash
  `f93870c16e9c4c580be428221de4cb78eac3a1bceb23812530828c869a0555e8`.
- Final full `.venv/Scripts/python.exe -m unittest discover -s tests -v`
  with `PYTHONPATH=src`: **171 passed, 10.306s, exit 0**. Changed Python files
  have no editor diagnostics. Existing fixture ML/MLP training checks software
  only. No new market training/inference, broker backtest, MQL5 compilation,
  Python/MQL entry parity, ONNX, demo observation or account operation ran.
- Keep SIGNAL ONLY / NO VALIDATED EDGE / NO TRADE. Entry MQL counterpart,
  session/DST qualification, real bid/ask quotes and cost/label evidence remain
  open. Separately register a feasibility/collection plan and matched baseline
  trial before new fitting. See the full [handoff](reports/ICT_ENTRY_IMPLEMENTATION_20261204.md).

## 2026-12-02 — MTF-RUNTIME-001 observer engineering and verification

- Continued from the registered [closed-bar MTF runtime protocol](docs/MTF_RUNTIME_PROTOCOL.md).
  Preserved inherited untracked observer work and verified
  `runtime/snapshots/inherited_mtf_20261201.bundle`; it contains complete
  history through clean HEAD `e9f72af`. No source export or prior report changed.
- Reviewed the Python runtime, MQL5 observer/core, golden builder and verifier.
  Added synthetic-only integrity tests in `tests/test_mtf_golden.py` for vector
  tampering, code hashes, output schema, missing/duplicate cases and mismatch.
  These tests do not represent market evidence or an MQL run.
- Configured existing `.venv/Scripts/python.exe` (Python 3.12.8). Focused
  command `$env:PYTHONPATH='src'; .venv/Scripts/python.exe -m unittest
  tests.test_mtf_golden tests.test_signal_runtime -v`: 13 passed. Full command
  `$env:PYTHONPATH='src'; .venv/Scripts/python.exe -m unittest discover -s
  tests -v`: 141 passed in 7.970 seconds, exit 0. An initial run without
  `PYTHONPATH=src` failed imports; this was an invocation setup issue, and the
  configured command above passed. `git diff --check` passed.
- Compiled with installed MetaEditor using
  `& 'C:/Program Files/MetaTrader 5/MetaEditor64.exe' /compile:'E:/Project/ict_statistical_edge_ea/mql5/Experts/ICT_MTF_Observer.mq5' /log:'E:/Project/ict_statistical_edge_ea/runtime/verification/ICT_MTF_Observer_compile_20261202.log'`
  and
  `& 'C:/Program Files/MetaTrader 5/MetaEditor64.exe' /compile:'E:/Project/ict_statistical_edge_ea/mql5/Scripts/VerifyMTFObserver.mq5' /log:'E:/Project/ict_statistical_edge_ea/runtime/verification/VerifyMTFObserver_compile_20261202.log'`.
  Both logs
  report **0 errors, 0 warnings**. Logs are preserved in ignored
  `runtime/verification/`.
- Ran
  `.venv/Scripts/python.exe -m ict_statistical_edge.mtf_golden build --data-dir
  datasets/Exness-MT5Trial6/EURUSD --output-dir
  runtime/verification/mtf_golden_20261202 --symbol EURUSD --samples 256`
  with `PYTHONPATH=src`. The builder recorded five source CSV hashes and code
  hashes. It selected 256 evenly spaced decisions, emitted 1,280 frame cases,
  and marked 1,270 valid in Python. `vectors.csv` SHA-256:
  `748d92f5932fd12192fe97fb391b0185426fc9300e7faaea095a0912e1b6b1ef`;
  `expected.json` SHA-256:
  `bc3dd5a66ac974f50f71a26088353599603656b6f46134ae522d4d5093fb5c43`.
- Expected values were **not** compared to actual MQL output. The compiled
  script was not run in an isolated MT5 runtime. No broker backtest, training,
  prospective observation, demo or live account operation ran. Existing history
  remains development data; no edge or trading authorization is inferred.
- Next gate: execute the compiled verifier in a clean isolated MT5 runtime,
  preserve actual output plus run provenance, then run `mtf_golden verify`.
  Separately resolve any parity mismatches before considering prospective demo
  observation. Keep SIGNAL ONLY / NO TRADE pending all existing evidence gates.

## 2026-11-30 — Master request audit and causal source/context implementation

- Read the complete attached master prompt (SHA-256
  `40fd316782d015be213c0c551d020deec85e347de032d23f29f8782570eff838`) without editing it.
  Inspected repository inventory, source algorithms, tests, protocols, past
  reports, risk and export paths. Clean inherited HEAD `965eced`; snapshotted
  with `git bundle create runtime/snapshots/inherited_master_20261130.bundle --all`
  and verified with `git bundle verify runtime/snapshots/inherited_master_20261130.bundle`.
- Applied Python fact-grounded coding: existing interpreter configured to
  `.venv/Scripts/python.exe`, Python 3.12.8; no new packages. Baseline unittest
  reported 100 passed in 10.473s (PowerShell Tee/stderr wrapper exit 1 recorded,
  not mistaken for a failed unittest). Final direct process exit confirmed 0.
- Read CFTC overview and Disaggregated explanatory notes in browser. Read-only
  inspection of `global_futures_oi` / `crawl_data_finance` source/headers/schema
  confirmed potential reuse and missing release-vintage guarantees. No database
  connection, credentials, related-project mutation or paid-source scraping.
- Registered MASTER-DATA-001 in `8f92a29` before source execution. Git required
  sandbox escalation and command-local `-c safe.directory=E:/Project/ict_statistical_edge_ea`
  because sandbox/user ownership differs; no global configuration changes.
- Added source/context code and 28 software tests. Implemented Legacy,
  Disaggregated and TFF local parsing, immutable raw/normalized manifests,
  re-derivation checks, as-of revisions, freshness, COT/OI statistics, feature
  packets, IPDA/ADR/ranking/seasonality and DST timestamp anchors. Preserved
  existing model/risk behavior; no new feature used by old model weights.
- Ran the exact import, source qualification v1/v2, focused/full test and
  saved-evidence verification commands listed in
  [the implementation report](reports/MASTER_IMPLEMENTATION_20261130.md#tái-lập).
  The report also retains the exact inline hash/count verification command.
- Actual CFTC local import: 3,625 report rows / 107 financial market codes /
  18,125 group observations / 535 series; dates 2026-01-06–2026-10-13. All
  observations available only from 2026-11-30T08:16:16.000441Z. At max_age 14
  days, all 2,140 registered window checks unavailable; v2 reason is
  `stale_observation`. No guessed publication date or historical macro feature.
- Real broker audit: unchanged original hashes, 134,431 rows including 391 D1
  bars. Existing M5-EPISODE verifier independently reconciles its saved evidence
  and current unchanged source/protocol hashes; no old empirical result overwritten.
- Final full suite: 128 tests passed in 7.978s, process exit 0. New code/test
  editor diagnostics clear. No new market training, broker backtest, MQL5
  compile, ONNX/golden parity or forward test ran. Inherited ML/MLP fixture
  training in unittest verifies software only.
- Latest output SHA-256:
  `c64ade8b22a344bf5a6424d8860e018d454ade7a89f0686c2a4b60d13eb69511`.
  Raw/snapshots/generated results remain ignored. Next evidence gate: qualified
  commodity vintages/roll/calendar/mapping and verified execution costs/ticks,
  then preregistered matched-baseline feature trials. No neural escalation after
  failed baseline gates; SIGNAL ONLY / NO TRADE retained. Full EA incomplete.

## 2026-11-30 — causal opportunity research, multi-source snapshots and testing

- Read the project rules and inherited state; Git working tree was clean at `c04d4fe`. Before editing, created `runtime/snapshots/inherited_20261130.bundle` with `git bundle create runtime/snapshots/inherited_20261130.bundle --all`; SHA-256 `255b38c98bbdc8c39cfb056557fce15e632e516405936dac90fa06a61cdffc84`. No raw data, reports or user changes were removed.
- Configured the existing `.venv/Scripts/python.exe` (Python 3.12.8; NumPy 2.5.5). Baseline command with `PYTHONPATH=src`: `.venv/Scripts/python.exe -m unittest discover -s tests -q`; 82 tests passed in 6.871 seconds. No dependency installation or broker connection was needed.
- Retrieved primary scikit-learn leakage/split/scaling pages, ECB policy, MQL5 UTC/history documentation, Guo et al.'s paper page/abstract, Grinsztajn et al.'s paper page/abstract and PyTorch's versioned reproducibility page. Recorded scope/limits in [FOUNDATIONS.md](research/literature/FOUNDATIONS.md#web-review--2026-11-30). SSRN returned 403 and was excluded as reviewed evidence; the web reader did not support the XML content type.
- Registered [M5-EPISODE-001](docs/M5_EPISODE_PROTOCOL.md) in local commit `cca954c` before running its schedule or fit. Before execution, recorded the sparse-class feasibility amendment in `8f13c8e`: minimum 20 to 1 using only class counts from the already completed M5-COND-001. No claim of reliable sparse-class calibration follows. Git writes required sandbox escalation and a command-local `safe.directory` for this exact repository; no global Git configuration changed.
- Implemented bounded-memory CSV iteration/profiling, chunked hashing, strict schema checks, outcome-blind full-horizon opportunity scheduling, train-only pattern/direction frequency references, optional model controls and a preliminary neural-training gate. Added immutable ECB snapshots/imports with retrieval/import-time availability and hash checks. The established src layout and existing risk/execution defaults remain.
- First ECB command `.venv/Scripts/python.exe -m ict_statistical_edge.reference_data --output-dir datasets/reference/ECB_20261130` failed with WinError 10013 (sandbox sockets). Escalated retry to `ECB_20261130_network` failed CERTIFICATE_VERIFY_FAILED. Certificate validation was never disabled; partial attempts were preserved without a usable manifest.
- Downloaded the fixed official ECB XML using Windows `Invoke-WebRequest -Uri 'https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.xml' -OutFile 'E:/Project/ict_statistical_edge_ea/datasets/reference/ecb_20261130_system.xml' -UseBasicParsing`, after checking the destination did not exist. Imported with `.venv/Scripts/python.exe -m ict_statistical_edge.reference_data --output-dir datasets/reference/ECB_20261130_import --raw-file datasets/reference/ecb_20261130_system.xml`. Actual raw bytes 8,234,678; USD rows 7,146; observation dates 1999-01-04–2026-11-27; last value 1.0957; availability 2026-11-30T03:02:22.091085Z. The manifest records local import, no observed resolved URL/HTTP headers, and hashes. No current-vintage observation entered historical training.
- The first expanded full suite passed 100 tests in 9.697 seconds. A focused gate suite then passed 7 tests after improving the zero-selection rejection explanation. Committed verified implementation/tests as `5980c3b` before the broker experiment.
- Ran exactly `.venv/Scripts/python.exe -m ict_statistical_edge.opportunity_experiment --data-dir datasets/Exness-MT5Trial6/EURUSD --output reports/generated/EURUSD_m5_episode_20261130.json` with `PYTHONPATH=src`. All five original CSV hashes and metadata coverage matched before/after. Streamed scan profiled 134,431 real rows; M5 tracked-allocation peak was 60,460 bytes (not process RSS/training memory).
- Schedule: 2,231 decisions fixed before labels; 1,953 eligible matches and 278 exclusions retaining their reservations. Preliminary November 2025 gate: 213 scored decisions; calibrated logistic Brier 0.338527 versus frequency 0.324490; selected 6, mean assumed net R -1.120144. All four progression checks failed, so no neural training ran.
- Monthly evaluation: January/March/April scored 723 decisions; February's 223 events remain unavailable because calibration had zero TIMEOUT examples. Pooled frequency Brier/log loss 0.375716/0.638086, calibrated logistic 0.391809/0.689617. Logistic EV selection: 26 decisions, mean assumed net R -0.537763. Negative results and raw/calibrated alternatives retained; no tuning followed. Full [implementation and results report](reports/IMPLEMENTATION_RESEARCH_20261130.md).
- Ran `.venv/Scripts/python.exe scripts/verify_episode_report.py --report reports/generated/EURUSD_m5_episode_20261130.json --reference-snapshot datasets/reference/ECB_20261130_import`. Independently recomputed weighted pooled arithmetic/counts and the gate from saved summaries, checked source/code/protocol hashes, schedule partition counts, class/reliability populations and ECB as-of boundaries. It does not reconstruct every raw label independently or authenticate fills. JSON SHA-256 `d0c86e829c7b273cb8a4e9da091276abbaa4f8ccfbc1f5a52de123a19bc7711c`.
- Final full command `.venv/Scripts/python.exe -m unittest discover -s tests -v` passed **100 tests in 7.117 seconds**; actual output retained in ignored `runtime/verification/unittest_20261130.log`. Changed production modules had no editor diagnostics. The existing unit fixtures also train small models only to verify software; those runs are not market evidence.
- No new MQL5 compilation, MT5 Strategy Tester/broker real-tick backtest, PyTorch/ONNX training, Python/MQL5 golden comparison, demo forward test, account operation, publication or deployment ran. The prior exporter compilation remains dated 2026-11-26. Model/label construction is still in RAM; no large-scale training benchmark is claimed.
- Decision remains **NO VALIDATED EDGE / NO TRADE**, **SIGNAL ONLY**. Next evidence gate: verified bid/ask ticks and cash costs, documented session calendar and vintage availability; separately register the next hypothesis and a prospective untouched evaluation contract. Strong matched-baseline forecasts and robust net expectancy must precede larger deep architectures or model export.

## 2026-11-26 — inherited audit and M5-COND-001

- Read the supplied master prompt without changing its read-only attachment. Inherited the existing source, five broker datasets and historical reports. No Git history was present; saved the original source as local baseline commit `523e32f` before implementation.
- Configured and checked the existing Python 3.12.8 environment; baseline unittest suite passed 34 tests. NumPy 2.5.5 and MetaTrader5 Python package 5.0.6231 are installed. No MT5 account connection, settings change or order operation was performed.
- Reproduced and corrected outcome-dependent horizon eligibility, full-horizon split purging and ambiguous conditional TP probability semantics. Historical reports remain unchanged; their exact values do not represent the corrected eligibility policy.
- Recorded [the M5 conditional protocol](docs/M5_CONDITIONAL_PROTOCOL.md) and experiment registry before its first run. Implemented closed/as-of context, three-way probabilities, logistic and two MLP feature variants, separate chronological temperature calibration, fixed hypothetical EV diagnostics and descriptive block intervals.
- Ran `python -m ict_statistical_edge.conditional_experiment --data-dir datasets/Exness-MT5Trial6/EURUSD --output reports/generated/EURUSD_m5_conditional_20261126.json` with the configured virtualenv and `PYTHONPATH=src`. The command completed on real broker history. Result: 19,978 evaluated events; class-frequency Brier 0.3754, calibrated M5 logistic 0.3798, M5 MLP 0.4037, MTF MLP 0.4176. All learned pooled diagnostic selection returns are negative. See [the full result](reports/M5_CONDITIONAL_20261126.md).
- Implemented independent restart-persistent research risk limits. Cross-review reproduced a budget omission near daily/weekly/drawdown floors with open exposure; corrected it and added regressions. Broker cash calculations, reconciliation, execution integration and recovery policy remain external requirements.
- Retrieved Guo et al.'s calibration paper page and official MQL5 ONNX runtime documentation; recorded selected foundations with explicit limits. The PyTorch stable URL returned a redirect page and was not treated as reviewed implementation evidence.
- Compiled the inherited MQL5 exporter using local MetaEditor without running it: build log reports zero errors/warnings and local EX5 exists. No EA, ONNX parity, real-tick test, final holdout evaluation or demo forward test ran.
- Final complete suite: 82 tests passed in 9.578 seconds. Editor diagnostics found no errors. Current experiment code/protocol hashes match the saved run; pooled populations, reliability counts and probability sums passed consistency checks. Git diff whitespace check passed.
- Decision: reject progression of this fixed trial; retain `NO VALIDATED EDGE / NO TRADE`. Do not keep tuning these evaluation results. Next research requires a separately registered hypothesis and stronger execution/data evidence.

2026-12-22 ENGINE-REF-001: [commands, hashes and limits](reports/ENGINE_REF_001.md). Display proxy only; 8 focused / 193 full passed, EA and test compiled clean, MQL runtime pending. No market trial. Next: tick/cost verification and parity. SIGNAL ONLY / NO TRADE.

2026-12-22 TESTER-001 [commands and limits](docs/TESTER_001.md): isolated tester code only, final EA/script 0 errors 0 warnings; 2 focused / 195 total Python passed. No market run. Next isolated MQL runtime and verified broker costs. NO TRADE.

2026-12-22 ACCOUNT-001: [commands, hashes, limitations and operation](docs/ACCOUNT_001.md). Explicit opt-in DEMO_AUTO / LIVE_AUTO code, separate from tester, default SIGNAL_ONLY. No accounts activated. Auto, Tester and ledger test compiled 0 errors/0 warnings after fixing Tester loss declaration. 6 static boundary checks and 199 full Python tests passed. No MQL runtime, training, parity, market test or deployment. NO VALIDATED EDGE / NO TRADE; next: verified costs, isolated execution/recovery and demo forward validation.
