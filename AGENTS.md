# Project working rules

## Research integrity

- Preserve existing source, raw broker exports, metadata and past reports. Never invent market data, fills, order books or empirical results. Small artificial fixtures belong only in unit tests and must be identified as such.
- Use only fully closed candles available at the signal time. Record feature availability, label horizons, UTC boundaries and input/code hashes. Fit preprocessing, models and calibration on separate chronological prefixes; purge full planned horizons and keep simultaneous events together.
- Previously examined history is development data. Never call it a fresh final holdout. Register each new model/feature/threshold trial before execution and retain negative results.
- Compare simple baselines before adding architecture. Complex models, ONNX deployment and automated trading require supporting out-of-sample evidence, verified costs, execution parity and demo forward validation.
- Current project decision is NO VALIDATED EDGE / NO TRADE. Default mode is SIGNAL ONLY; live trading, martingale and grids remain disabled. Risk limits are independent of model predictions.

## Implementation and checks

- Keep the existing src package layout; do not create empty modules to imitate a roadmap. Use optional dependencies for optional research and broker bridges.
- Validate non-finite values and invalid time/schema/configuration inputs. Fail closed when evidence, data, model output or persisted risk state is invalid.
- Run focused regression tests for behavioral changes and the full existing unittest suite before delivery. Test future-data invariance, chronological split boundaries and missing/ambiguous paths when relevant.
- Training on test fixtures verifies software only. State separately which training, broker backtests, MQL5 compilation and Python/MQL5 golden comparisons actually ran.

## Git and handoff

- Snapshot the inherited code before editing; keep raw datasets, environments, generated bulk output and credentials out of Git. Never reset or remove user work.
- Use local commits for coherent verified changes. Do not publish, deploy or activate trading as a side effect of research.
- Update PROJECT_STATE.md, RESEARCH_LOG.md and EXPERIMENT_REGISTRY.md after substantive work, recording exact commands, results, limitations and the next evidence gate.
- Acceptance requires reproducible code and tests, truthful evidence and explicit unresolved gates. No profitability or capital-preservation guarantees.
