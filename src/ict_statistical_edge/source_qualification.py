"""Reproduce MASTER-DATA-001 source qualification without training or trading."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import platform

from .cot_data import load_snapshot, positioning_features
from .data import scan_csv, sha256_file
from .point_in_time import asof_history


def qualify(snapshot: Path, broker_dir: Path) -> dict:
    records, manifest = load_snapshot(snapshot)
    cutoff = datetime.fromisoformat(manifest["available_at"])
    grouped = defaultdict(list)
    for record in records:
        grouped[record.key].append(record)
    reports = []
    for key, rows in sorted(grouped.items()):
        if asof_history(rows, key, cutoff - timedelta(microseconds=1), max_age=timedelta(days=14)):
            raise ValueError("snapshot leaked before its receipt time")
        for window in (13, 26, 52, 156):
            report = positioning_features(rows, key, cutoff, window=window, max_age=timedelta(days=14))
            reports.append({"key": asdict(key), "window_reports": window, "status": report["status"],
                            "reason": report.get("reason")})
    metadata_path = broker_dir / "EURUSD_source.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8-sig"))
    if metadata.get("symbol") != "EURUSD" or metadata.get("server") != "Exness-MT5Trial6":
        raise ValueError("broker source differs from frozen protocol")
    sources = {}
    for timeframe in ("M5", "M15", "H1", "H4", "D1"):
        path = broker_dir / f"EURUSD_{timeframe}.csv"
        source_hash = sha256_file(path)
        if source_hash != metadata.get("timeframes", {}).get(timeframe, {}).get("sha256"):
            raise ValueError("broker hash differs from original export")
        sources[timeframe] = {"sha256": source_hash, "quality": asdict(scan_csv(path, timeframe, expected_symbol="EURUSD"))}
    module_dir = Path(__file__).resolve().parent
    protocol = module_dir.parents[1] / "docs" / "MASTER_UPGRADE_PROTOCOL.md"
    return {"qualification_id": "MASTER-DATA-001", "generated_at": datetime.now(timezone.utc).isoformat(),
        "decision": "NO VALIDATED EDGE / NO TRADE", "execution_mode": "SIGNAL ONLY",
        "new_model_training_ran": False, "new_broker_backtest_ran": False,
        "snapshot": manifest, "snapshot_manifest_sha256": sha256_file(snapshot / "manifest.json"),
        "asof": cutoff.isoformat(), "max_observation_age_days": 14,
        "series": len(grouped), "historical_availability_check": "all series unavailable before receipt",
        "feature_status_counts": dict(Counter(report["status"] for report in reports)),
        "feature_qualification": reports, "broker_sources": sources,
        "broker_metadata_sha256": sha256_file(metadata_path),
        "protocol_sha256": sha256_file(protocol),
        "code_sha256": {name: sha256_file(module_dir / name) for name in
                        ("cot_data.py", "point_in_time.py", "market_context.py", "source_qualification.py", "data.py")},
        "environment": {"python": platform.python_version()},
        "reason_codes": ["NO_VALIDATED_EDGE", "COSTS_UNVERIFIED", "NO_FRESH_HOLDOUT",
                         "NO_TICK_PARITY", "NO_DEMO_FORWARD", "NEW_FEATURES_NOT_EMPIRICALLY_TESTED"],
        "limitations": ["Local CFTC provenance is not independently authenticated.",
            "TFF financial market codes are not a qualified commodity/CFD trading universe.",
            "No predictive features are scored on broker history; source validation only.",
            "Monthly seasonality, IPDA and relative strength have software tests only.",
            "No PostgreSQL access, account action, MQL5 compile or ONNX export occurred."]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--broker-dir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    if args.output.exists():
        parser.error("output exists; choose a new path")
    result = qualify(args.snapshot, args.broker_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"decision": result["decision"], "series": result["series"],
                      "feature_status_counts": result["feature_status_counts"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
