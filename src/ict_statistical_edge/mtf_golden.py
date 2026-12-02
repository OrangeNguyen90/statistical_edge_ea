"""Immutable real-data engineering vectors and strict actual-MQL comparison.

No model training, simulated orders, labels or performance estimates. Expected
Python values alone never count as MQL execution. Use distinct new directories.
"""

from __future__ import annotations

import argparse
from bisect import bisect_right
import csv
from dataclasses import asdict
from datetime import timedelta
import json
from pathlib import Path

from .data import TF_MINUTES, load_csv, sha256_file
from .signal_runtime import CONTRACT, RuntimeConfig, frame_observation


ROOT = Path(__file__).resolve().parents[2]
CODE_FILES = (
    "src/ict_statistical_edge/signal_runtime.py",
    "src/ict_statistical_edge/mtf_golden.py",
    "src/ict_statistical_edge/patterns.py",
    "src/ict_statistical_edge/data.py",
    "mql5/Include/MTFObserverCore.mqh",
    "mql5/Experts/ICT_MTF_Observer.mq5",
    "mql5/Scripts/VerifyMTFObserver.mq5",
    "docs/MTF_RUNTIME_PROTOCOL.md",
)
FIELDS = ("case_id", "valid", "mask", "bias", "gaps", "available_epoch")


def build_vectors(data_dir: Path, output_dir: Path, symbol: str = "EURUSD",
                  samples: int = 256) -> dict:
    if type(samples) is not int or not 1 <= samples <= 10000:
        raise ValueError("samples must be between 1 and 10000")
    if not symbol or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-" for c in symbol):
        raise ValueError("invalid symbol")
    config = RuntimeConfig()
    frames = (config.base,) + config.contexts
    paths = {tf: data_dir / f"{symbol}_{tf}.csv" for tf in frames}
    hashes = {tf: sha256_file(path) for tf, path in paths.items()}
    datasets = {tf: load_csv(path, tf, expected_symbol=symbol)[0] for tf, path in paths.items()}
    closes = {tf: [bar.time + timedelta(minutes=TF_MINUTES[tf]) for bar in bars]
              for tf, bars in datasets.items()}
    earliest = max(values[19] for values in closes.values() if len(values) >= 20)
    if any(len(bars) < 21 for bars in datasets.values()):
        raise ValueError("insufficient source history")
    indices = [i for i in range(20, len(closes[config.base])) if closes[config.base][i] >= earliest]
    if not indices:
        raise ValueError("no overlapping source history")
    # Fixed evenly spaced coverage, not outcome/pattern-selected observations.
    selected = sorted({indices[round(j * (len(indices)-1) / max(1, samples-1))]
                       for j in range(min(samples, len(indices)))})
    output_dir.mkdir(parents=True, exist_ok=False)
    expected = []
    with (output_dir / "vectors.csv").open("x", encoding="ascii", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        for i in selected:
            asof = closes[config.base][i]
            for tf in frames:
                base = tf == config.base
                end = bisect_right(closes[tf], asof)
                window = datasets[tf][max(0, end-(21 if base else 20)):end]
                case_id = f"{i}_{tf}"
                row = dict(zip(FIELDS, (case_id, 0, 0, 0, 0, 0)))
                try:
                    result = frame_observation(window, tf, asof, base=base)
                except ValueError:
                    pass  # Negative cases retained; invalid output fields are canonical zero.
                else:
                    row.update(valid=1, mask=result.candidate_mask, bias=result.direction,
                               gaps=result.gaps, available_epoch=int(result.available_at.timestamp()))
                expected.append(row)
                writer.writerow((case_id, TF_MINUTES[tf]*60, int(asof.timestamp()), int(base), len(window)))
                for bar in window:
                    if bar.spread_points is None or bar.spread_points != int(bar.spread_points):
                        raise ValueError("MQL rates require integral nonmissing spread")
                    writer.writerow((int(bar.time.timestamp()), *(format(x, ".17g") for x in
                                     (bar.open, bar.high, bar.low, bar.close)), bar.tick_volume, int(bar.spread_points)))
    if hashes != {tf: sha256_file(path) for tf, path in paths.items()}:
        raise ValueError("source changed during vector construction")
    report = {
        "contract": CONTRACT, "scope": "engineering_only_previously_examined_development_data",
        "mql_execution": "NOT RUN", "symbol": symbol, "config": asdict(config),
        "source_sha256": hashes, "source_rows": {tf: len(bars) for tf, bars in datasets.items()},
        "code_sha256": {name: sha256_file(ROOT / name) for name in CODE_FILES},
        "vectors_sha256": sha256_file(output_dir / "vectors.csv"),
        "observations": len(selected), "cases": expected,
    }
    with (output_dir / "expected.json").open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
        handle.write("\n")
    return {"observations": len(selected), "frame_cases": len(expected),
            "valid_cases": sum(row["valid"] for row in expected), "mql_execution": "NOT RUN"}


def verify_vectors(directory: Path, actual: Path) -> dict:
    expected_path = directory / "expected.json"
    report = json.loads(expected_path.read_text(encoding="utf-8"))
    if report["contract"] != CONTRACT or report["vectors_sha256"] != sha256_file(directory / "vectors.csv"):
        raise ValueError("contract or vector hash mismatch")
    for name in CODE_FILES:
        if report["code_sha256"].get(name) != sha256_file(ROOT / name):
            raise ValueError(f"code hash mismatch: {name}")
    expected = {row["case_id"]: row for row in report["cases"]}
    if not expected or len(expected) != len(report["cases"]):
        raise ValueError("empty or duplicate expected cases")
    observed = {}
    with actual.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != list(FIELDS):
            raise ValueError("actual MQL output schema mismatch")
        for row in reader:
            if set(row) != set(FIELDS) or any(v is None for v in row.values()):
                raise ValueError("malformed actual output")
            key = row["case_id"]
            if key in observed:
                raise ValueError("duplicate actual case")
            observed[key] = {name: row[name] if name == "case_id" else int(row[name]) for name in FIELDS}
    if observed != expected:
        missing = len(set(expected)-set(observed))
        extra = len(set(observed)-set(expected))
        mismatches = sum(observed[key] != expected[key] for key in set(expected) & set(observed))
        raise ValueError(f"MQL comparison failed: missing={missing}, extra={extra}, mismatches={mismatches}")
    return {"status": "MATCH", "frame_cases": len(expected),
            "expected_sha256": sha256_file(expected_path), "actual_sha256": sha256_file(actual),
            "limitation": "Caller must retain actual MQL run provenance; CSV equality alone cannot authenticate execution."}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build")
    build.add_argument("--data-dir", type=Path, required=True)
    build.add_argument("--output-dir", type=Path, required=True)
    build.add_argument("--symbol", default="EURUSD")
    build.add_argument("--samples", type=int, default=256)
    check = sub.add_parser("verify")
    check.add_argument("--directory", type=Path, required=True)
    check.add_argument("--actual", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "build":
        result = build_vectors(args.data_dir, args.output_dir, args.symbol, args.samples)
    else:
        result = verify_vectors(args.directory, args.actual)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
