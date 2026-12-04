"""Verify saved identities/counts and deterministically replay the fixed audit.

Replay shares the tested adapter. It is not independent algorithm validation,
MQL execution evidence, a market backtest, or authentication of broker files.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import tempfile

from ict_statistical_edge.data import sha256_file
from ict_statistical_edge.entry import CONTRACT, EntryConfig, SCHEMA_SHA256
from ict_statistical_edge.entry_audit import CODE_FILES, ROOT, audit


def verify(report_path: Path, data_dir: Path) -> dict:
    saved = json.loads(report_path.read_text(encoding="utf-8"))
    if (saved.get("contract") != CONTRACT or saved.get("policy_sha256") != EntryConfig().sha256
            or saved.get("schema_sha256") != SCHEMA_SHA256
            or saved.get("protocol_sha256") != sha256_file(ROOT / "docs/ICT_ENTRY_PROTOCOL.md")):
        raise ValueError("contract/policy/schema/protocol mismatch")
    expected_code = {name: sha256_file(ROOT / "src/ict_statistical_edge" / name) for name in CODE_FILES}
    if saved.get("code_sha256") != expected_code:
        raise ValueError("code hash mismatch")
    cases = saved.get("cases")
    if not isinstance(cases, list) or not cases or len(cases) != saved.get("observations"):
        raise ValueError("observation count mismatch")
    reasons = dict(sorted(Counter(row["reason"] for row in cases).items()))
    stages = dict(sorted(Counter(stage for row in cases for stage in row["passed"]).items()))
    if reasons != saved.get("reasons") or stages != saved.get("stage_pass_counts"):
        raise ValueError("reason/stage arithmetic mismatch")
    if any(row.get("execution_allowed") is not False or row.get("candidate") is not None for row in cases):
        raise ValueError("audit must never supply quotes, candidates or execution permission")
    if sum(row["features"] is not None for row in cases) != saved.get("structural_passes"):
        raise ValueError("structural count mismatch")
    # Reconstruct all timestamps, window hashes, evidence and rejections. Only
    # generation time is expected to change. Temporary output is not a new trial.
    with tempfile.TemporaryDirectory() as directory:
        replay_path = Path(directory) / "replay.json"
        audit(data_dir, replay_path)
        replay = json.loads(replay_path.read_text(encoding="utf-8"))
    if {k: v for k, v in saved.items() if k != "generated_at_utc"} != {
            k: v for k, v in replay.items() if k != "generated_at_utc"}:
        raise ValueError("saved evidence differs from deterministic replay")
    return {"status": "MATCH", "observations": len(cases), "source_files": len(saved["sources"]),
            "source_rows": sum(value["quality"]["rows"] for value in saved["sources"].values()),
            "report_sha256": sha256_file(report_path), "market_training": "NOT RUN",
            "mql_entry_parity": "NOT RUN", "backtest": "NOT RUN"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.report, args.data_dir), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
