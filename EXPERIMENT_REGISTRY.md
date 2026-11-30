# Experiment registry

| ID | Status | Protocol | Evidence |
| --- | --- | --- | --- |
| Inherited pattern screens | Historical development; superseded eligibility semantics | [Research protocol](docs/RESEARCH_PROTOCOL.md) | [Original phase gate](reports/PHASE2_TO_7_GATE.md); historical outputs retained, not silently recomputed |
| M15-BINARY-001 | Completed exploratory trial, no validated edge | [Frozen M15 protocol](docs/ML_EXPERIMENT_PROTOCOL.md) | [2026-11-19 findings](reports/ML_DL_EXPLORATORY_20261119.md) |
| M5-COND-001 | Completed; progression rejected, no validated edge | [M5 conditional protocol](docs/M5_CONDITIONAL_PROTOCOL.md) | [2026-11-26 result](reports/M5_CONDITIONAL_20261126.md); 19,978 evaluation events; all learned variants worse than frequency reference |
| M5-EPISODE-001 | REGISTERED 2026-11-30 before execution | [Frozen episode protocol](docs/M5_EPISODE_PROTOCOL.md) | Two candidates plus one conditionally registered MLP; causal two-hour reservation; preliminary gate before monthly development evaluation |

Each feature/model/calibration/threshold variation counts as a trial. The new M5 trial compares three learned variants and a frequency baseline on previously studied development data. Its temperature grid is fitted on a reserved calibration window. No final holdout is designated by this registry.
