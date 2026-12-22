# Experiment registry

| ID | Status | Protocol | Evidence |
| --- | --- | --- | --- |
| CZ-ML-ABLATION-001 | Registered 2026-12-07; planned, NOT RUN; blocked on qualified quote/cost data and signal parity | [ML/DL roadmap](docs/ML_DL_RESEARCH_ROADMAP_20261207.md) | Planned matched no-trade/frequency/logistic and entry-vs-CZ ablations; MLP conditional on frozen progression gate; sequence DL deferred; no outcomes or fit executed |
| SIGNAL-UNIFY-001 | Engineering audit completed 2026-12-06; parity failed; no performance trial | [Unified signal contract](docs/UNIFIED_SIGNAL_PROTOCOL.md) | 128 fixed observations; 193 full tests pass; EA/verifiers compile; MQL output CSV exists but strict comparator reports 2 missing + 2 extra records; portable terminal synchronized demo account; no profitability evidence; SIGNAL ONLY |
| CZ-ENGINE-001 | Partial engineering verification continued 2026-12-06; parity failed | [Confluence contract](docs/CONFLUENCE_PROTOCOL.md) | Attachment hash frozen; broker-data audit and expected vectors retained; MQL verifier generated actual output, but record-set mismatch and contaminated offline-runtime assumption remain unresolved; no performance trial |
| ICT-ENTRY-001 | Python engineering completed 2026-12-04; no performance trial | [Entry contract](docs/ICT_ENTRY_PROTOCOL.md), original registration 6b11c11, audit clarification ba9cf49 | [Implementation/evidence](reports/ICT_ENTRY_IMPLEMENTATION_20261204.md); 171 tests; 256 broker timestamps, zero complete structural passes; saved replay MATCH; entry MQL port/parity and new model fit pending; SIGNAL ONLY |
| MTF-RUNTIME-001 | Engineering implementation completed; no predictive fit | [Runtime protocol](docs/MTF_RUNTIME_PROTOCOL.md) | EA and verifier compiled with 0 errors/warnings; 141 tests passed; 256-observation Python vectors built; actual MQL execution/parity pending; auto trading blocked |
| MASTER-DATA-001 | Completed source qualification; all 2,140 COT window checks stale; no predictive fit | [Frozen protocol](docs/MASTER_UPGRADE_PROTOCOL.md), registration commit 8f92a29 | [Audit](reports/MASTER_AUDIT_20261130.md), [implementation/result](reports/MASTER_IMPLEMENTATION_20261130.md); 128 tests passed; new feature performance trials remain unrun |
| Inherited pattern screens | Historical development; superseded eligibility semantics | [Research protocol](docs/RESEARCH_PROTOCOL.md) | [Original phase gate](reports/PHASE2_TO_7_GATE.md); historical outputs retained, not silently recomputed |
| M15-BINARY-001 | Completed exploratory trial, no validated edge | [Frozen M15 protocol](docs/ML_EXPERIMENT_PROTOCOL.md) | [2026-11-19 findings](reports/ML_DL_EXPLORATORY_20261119.md) |
| M5-COND-001 | Completed; progression rejected, no validated edge | [M5 conditional protocol](docs/M5_CONDITIONAL_PROTOCOL.md) | [2026-11-26 result](reports/M5_CONDITIONAL_20261126.md); 19,978 evaluation events; all learned variants worse than frequency reference |
| M5-EPISODE-001 | Completed 2026-11-30; preliminary gate rejected; MLP NOT RUN | [Frozen episode protocol](docs/M5_EPISODE_PROTOCOL.md) | [Implementation/test result](reports/IMPLEMENTATION_RESEARCH_20261130.md); 723 scored decisions; February unavailable (no calibration TIMEOUT); learned scores worse than frequency and selected net R negative |

Each feature/model/calibration/threshold variation counts as a trial. M5-COND-001
compares three learned variants and a frequency reference. M5-EPISODE-001
registers pattern/direction frequency and M5 logistic, a global frequency
reference, and one conditional M5+HTF MLP that was not run after gate failure.
Raw and calibrated comparisons and the fixed temperature grid remain visible.
All use previously studied development data; no final holdout is designated.

ICT-ENTRY-001 ran implementation `9f66f2b` on a fixed 256-point engineering
sample. It did not label outcomes, synthesize quotes, fit models or change
parameters after observing counts. All five CSV hashes match original metadata.
The Python compatibility gate checks declared model/probability identity only;
it is neither a trained model nor empirical validation. Source-derived weights
remain incompatible. The entry MQL counterpart and actual parity are pending.

MASTER-DATA-001 only qualifies sources and software. It does not register or
execute a predictive COT/seasonality/IPDA/ranking trial. Monthly context/DST
functions were tested solely with artificial unit fixtures as supporting
engineering. [Candidate hypotheses and ML/DL integration gates](docs/HYPOTHESIS_REGISTRY.md)
are proposals requiring separate concrete registration, not completed studies.
Both source-qualification JSON versions are preserved; v2 refines the missing/
stale/short-history reason codes without changing eligibility or fitting a model.

M5-EPISODE-001 was registered in `cca954c`. A feasibility amendment in `8f13c8e`
reduced the per-class minimum from 20 to 1 before its first schedule or fit,
using only the already published M5-COND-001 class counts. This does not verify
calibration with sparse classes; the zero-class February fold remains
INSUFFICIENT DATA. The broker run used implementation `5980c3b`. No tuning
followed the negative result. ECB acquisition is not a historical feature trial:
current-import availability prevents it from entering these training periods.

## ENGINE-REF-001 | 2026-12-22 | registered before implementation
Unchanged Unified WATCH/FILTERED; descriptive invalidation only, last 3 contiguous closed base bars, max(1 tick, 0.20 ATR), broker stop floor, short spread proxy. No model, selection, historical scoring or orders. Artificial checks only.

2026-12-22 ENGINE-REF-001: [commands, hashes and limits](reports/ENGINE_REF_001.md). Display proxy only; 8 focused / 193 full passed, EA and test compiled clean, MQL runtime pending. No market trial. Next: tick/cost verification and parity. SIGNAL ONLY / NO TRADE.

## TESTER-001 | 2026-12-22 | before implementation, no market evaluation
M5/H1/D1 filtered transitions only, 3-bar ENGINE-REF-001 stop, free D1 target, net planned reward >= risk, 12 M5 intervals exit, first tick within 60s. One position, 0.25% equity max planned loss, 1% UTC daily / 3% peak equity circuit breakers. Explicit cost and spread inputs. Tester only; no tuning or performance claims.

2026-12-22 TESTER-001 [commands and limits](docs/TESTER_001.md): isolated tester code only, final EA/script 0 errors 0 warnings; 2 focused / 195 total Python passed. No market run. Next isolated MQL runtime and verified broker costs. NO TRADE.

## ACCOUNT-001 | 2026-12-22 | pre-implementation
Explicit user request: opt-in demo and real execution adapter, not account activation. Reuse TESTER-001 signal, risk and exit rules unchanged. Add account binding, persistent circuit breakers, fresh transition after startup and reconciliation. Engineering checks only; no market trial, model, optimization or performance claim. Baseline 5773169309a15ff104cd885734553a3fa18ab88b.

2026-12-22 ACCOUNT-001: [commands, hashes, limitations and operation](docs/ACCOUNT_001.md). Explicit opt-in DEMO_AUTO / LIVE_AUTO code, separate from tester, default SIGNAL_ONLY. No accounts activated. Auto, Tester and ledger test compiled 0 errors/0 warnings after fixing Tester loss declaration. 6 static boundary checks and 199 full Python tests passed. No MQL runtime, training, parity, market test or deployment. NO VALIDATED EDGE / NO TRADE; next: verified costs, isolated execution/recovery and demo forward validation.
