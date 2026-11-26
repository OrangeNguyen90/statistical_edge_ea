# Phase 1 delivery and verification — 2026-11-18

## Delivered

- `reports/PHASE1_AUDIT.md`: existing EA source and evidence audit, with a reuse/defer module map.
- `docs/ADR-0001.md`: independent architecture and fail-closed deployment boundary.
- `docs/RESEARCH_PROTOCOL.md`: explicit hypothesis, ten closed-bar candidate definitions, chronological split and acceptance gate.
- `mql5/Scripts/ExportClosedBars.mq5`: closed-candle broker export script.
- `src/ict_statistical_edge/`: strict CSV quality checks, as-of MTF access, candidate detection, conservative OHLC outcome screen, CLI and provenance hashes.
- `tests/test_research.py`: data and methodology regression checks.

## Executed checks

Environment: configured system Python 3.12.8 (project requires Python ≥3.11). Command: `PYTHONPATH=src python -m unittest discover -s tests -v`. Result: **10 tests passed, 0 failed**, including DST ambiguity, duplicate and gap handling, HTF close timing, spread, same-candle stop/target ambiguity, missing-bar exclusion and a holdout signal check. That holdout check did not cover outcomes crossing the boundary; a later audit identified and corrected that defect, as documented in the Phase 2–7 gate report. CLI `--help` exited 0. VS Code Problems reported no errors for the workspace.

## Not yet evidenced

No broker historical data was present in the searched project folders, so there is no data-quality result, pattern count, estimated probability, profitability or OOS claim. The exporter has not been compiled or run in MT5. No MQL5 trading EA exists in this repository. Real-tick fills, walk-forward, block bootstrap, multiple-testing adjustment, calibration, risk service integration and Python/MQL5 feature parity remain later gates. Current outcome: **NO VALIDATED EDGE**.

## Next input and acceptance

Supply one broker/symbol with M5, M15, H1, H4 and D1 exports; broker timezone history, point/tick specifications, spread and commission evidence. Phase 2 begins with a quality report. Any rejected data window or candidate will remain recorded. No automatic trade is allowed until a locked candidate passes the full protocol and MT5 demo checks.
