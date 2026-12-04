"""Fixed 256-observation engineering audit on preserved EURUSD broker bars.

No historical quotes, labels, model fitting, returns or execution are generated.
"""
from __future__ import annotations

import argparse
from bisect import bisect_right
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

from .data import TF_MINUTES, load_csv, sha256_file
from .entry import CONTRACT, COUNTS, EntryConfig, SCHEMA_SHA256, evaluate_entry

ROOT = Path(__file__).resolve().parents[2]
CODE_FILES = ("entry.py", "entry_model.py", "entry_audit.py", "data.py", "signal_runtime.py", "point_in_time.py")


def audit(data_dir: Path, output: Path) -> dict:
    if output.exists():
        raise ValueError("output exists; preserve prior evidence")
    metadata_path = data_dir / "EURUSD_source.json"
    metadata_hash = sha256_file(metadata_path)
    metadata = json.loads(metadata_path.read_text(encoding="utf-8-sig"))
    if metadata.get("symbol") != "EURUSD" or metadata.get("server") != "Exness-MT5Trial6":
        raise ValueError("source differs from registered broker/symbol")
    datasets, sources, paths = {}, {}, {}
    for tf, _ in COUNTS:
        path = data_dir / f"EURUSD_{tf}.csv"
        checksum = sha256_file(path)
        if checksum != metadata.get("timeframes", {}).get(tf, {}).get("sha256"):
            raise ValueError(f"{tf}: source hash differs from broker metadata")
        bars, quality = load_csv(path, tf, expected_symbol="EURUSD")
        datasets[tf], paths[tf] = bars, path
        sources[tf] = {"sha256": checksum, "quality": asdict(quality)}
    closes = {tf: [b.time + timedelta(minutes=TF_MINUTES[tf]) for b in bars]
              for tf, bars in datasets.items()}
    total = len(closes["M5"])
    count = min(256, total)
    if not count:
        raise ValueError("no M5 observations")
    selected = sorted({round(i*(total-1)/max(1, count-1)) for i in range(count)})
    cases = []
    for index in selected:
        signal_time = closes["M5"][index]
        windows = {}
        for tf, required in COUNTS:
            cutoff = signal_time-timedelta(minutes=5) if tf == "D1" else signal_time
            end = bisect_right(closes[tf], cutoff)
            windows[tf] = datasets[tf][max(0, end-required):end]
        result = evaluate_entry(windows, signal_time, signal_time)
        row = asdict(result)
        row["execution_allowed"] = result.execution_allowed
        row["feature_sha256"] = result.features.sha256 if result.features else None
        cases.append(row)
    if metadata_hash != sha256_file(metadata_path) or any(
            sources[tf]["sha256"] != sha256_file(path) for tf, path in paths.items()):
        raise ValueError("source changed during audit")
    report = {
        "contract": CONTRACT, "scope": "engineering_only_previously_examined_development_data",
        "generated_at_utc": datetime.now(timezone.utc), "decision": "NO VALIDATED EDGE / NO TRADE",
        "config": asdict(EntryConfig()), "policy_sha256": EntryConfig().sha256,
        "schema_sha256": SCHEMA_SHA256, "source_metadata_sha256": metadata_hash,
        "sources": sources, "observations": len(cases),
        "reasons": dict(sorted(Counter(row["reason"] for row in cases).items())),
        "structural_passes": sum(row["features"] is not None for row in cases),
        "stage_pass_counts": dict(sorted(Counter(stage for row in cases for stage in row["passed"]).items())),
        "code_sha256": {name: sha256_file(ROOT / "src/ict_statistical_edge" / name) for name in CODE_FILES},
        "protocol_sha256": sha256_file(ROOT / "docs/ICT_ENTRY_PROTOCOL.md"),
        "market_training": "NOT RUN", "quotes": "UNAVAILABLE", "backtest": "NOT RUN",
        "mql_entry_parity": "NOT RUN", "cases": cases,
        "limitations": ["OHLC evidence is not tick-level first-touch evidence.",
                        "D1 uses fixed 24-hour bars; session/DST qualification remains pending.",
                        "Full CSV validation reads historical files; per-decision features use closed prefixes.",
                        "Counts do not estimate profitability or predictive skill.",
                        "No synthetic quotes, model scores or fills. Risk/auto trading remain disabled."],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, allow_nan=False, default=lambda value: value.isoformat())
        handle.write("\n")
    return {key: report[key] for key in ("observations", "reasons", "structural_passes", "stage_pass_counts", "market_training", "quotes", "backtest")}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(audit(args.data_dir, args.output), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
