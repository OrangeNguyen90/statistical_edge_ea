"""Registered 128-point broker-data engineering audit and MQL comparison.

Immutable outputs; full source validation; no labels, quotes, fits or returns.
"""
from __future__ import annotations

import argparse
from bisect import bisect_right
from collections import Counter
import csv
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
import json
from math import isclose, isfinite
from pathlib import Path

from .confluence import CONTRACT, LOOKBACK, mapping, scan_frame
from .data import TF_MINUTES, load_csv, sha256_file
from .unified_signal import evaluate_unified

ROOT = Path(__file__).resolve().parents[2]
CODE_FILES = (
    "src/ict_statistical_edge/confluence.py", "src/ict_statistical_edge/unified_signal.py",
    "src/ict_statistical_edge/confluence_audit.py", "src/ict_statistical_edge/entry.py",
    "src/ict_statistical_edge/data.py", "src/ict_statistical_edge/signal_runtime.py",
    "mql5/Include/ConfluenceZoneCore.mqh", "mql5/Include/UnifiedSignalCore.mqh",
    "mql5/Include/ConfluenceZoneDisplay.mqh", "mql5/Experts/ICT_MTF_Observer.mq5",
    "mql5/Scripts/VerifyConfluence.mq5", "docs/CONFLUENCE_PROTOCOL.md",
    "docs/UNIFIED_SIGNAL_PROTOCOL.md",
)
FIELDS = ("case_id", "record", "id", "kind", "direction", "lower", "upper", "created",
          "confirmed", "updated", "expires", "state", "touches", "depth", "touched",
          "filled", "invalidated", "event_group", "parents")
FLOAT_FIELDS = {"lower", "upper", "depth"}
FEATURE_FIELDS = ("case_id", "signal_utc", "base", "id", "direction", "members", "kinds",
                  "timeframes", "available_utc", "source_event_groups", "kind", "lower",
                  "upper", "iou", "coefficient", "separation_atr", "width_atr")


def epoch(value):
    return int(value.timestamp()) if value is not None else 0


def row(case, record, key, **values):
    result = dict.fromkeys(FIELDS, "")
    result.update(case_id=case, record=record, id=key, **values)
    return result


def frame_rows(case, tf, frame):
    if frame is None:
        return [row(case, "FRAME", tf, state="BLOCKED")]
    result = [row(case, "FRAME", tf, state="VALID", direction=frame.structure.direction if frame.structure else 0,
                  lower=-1 if frame.high_taken is None else int(frame.high_taken),
                  upper=-1 if frame.low_taken is None else int(frame.low_taken),
                  confirmed=epoch(frame.evidence.available_at), touches=frame.evidence.gaps, depth=frame.atr)]
    for z in frame.zones:
        result.append(row(case, "ZONE", z.id, kind=z.kind, direction=z.direction,
                          lower=z.lower, upper=z.upper, created=epoch(z.created_at),
                          confirmed=epoch(z.confirmed_at), updated=epoch(z.updated_at),
                          expires=epoch(z.expires_at), state=z.state, touches=z.touches, depth=z.depth,
                          touched=epoch(z.touched_at), filled=epoch(z.fully_filled_at),
                          invalidated=epoch(z.invalidated_at), event_group=z.event_group,
                          parents=";".join(z.parents)))
    return result


def build(data_dir: Path, output_dir: Path) -> dict:
    if output_dir.exists():
        raise ValueError("output directory exists; preserve prior evidence")
    metadata_path = data_dir/"EURUSD_source.json"
    metadata_hash = sha256_file(metadata_path)
    metadata = json.loads(metadata_path.read_text(encoding="utf-8-sig"))
    if metadata.get("symbol") != "EURUSD" or metadata.get("server") != "Exness-MT5Trial6":
        raise ValueError("registered broker/symbol mismatch")
    paths = {tf: data_dir/f"EURUSD_{tf}.csv" for tf in ("M5", "M15", "H1", "H4", "D1")}
    hashes = {tf: sha256_file(path) for tf, path in paths.items()}
    if any(hashes[tf] != metadata.get("timeframes", {}).get(tf, {}).get("sha256") for tf in paths):
        raise ValueError("source hash differs from broker metadata")
    loaded = {tf: load_csv(path, tf, expected_symbol="EURUSD") for tf, path in paths.items()}
    datasets = {tf: pair[0] for tf, pair in loaded.items()}
    if any(not bars for bars in datasets.values()):
        raise ValueError("empty broker source")
    closes = {tf: [b.time+timedelta(minutes=TF_MINUTES[tf]) for b in bars] for tf, bars in datasets.items()}
    code_hashes = {name: sha256_file(ROOT/name) for name in CODE_FILES}
    output_dir.mkdir(parents=True, exist_ok=False)
    cases, expected = [], []
    with (output_dir/"vectors.csv").open("x", newline="", encoding="ascii") as vf, \
            (output_dir/"features.csv").open("x", newline="", encoding="utf-8") as ff:
        vectors = csv.writer(vf, lineterminator="\n")
        features = csv.DictWriter(ff, FEATURE_FIELDS, lineterminator="\n")
        features.writeheader()
        for base in ("M5", "M15"):
            n = len(datasets[base])
            indices = sorted({round(i*(n-1)/63) for i in range(64)})
            for index in indices:
                asof = closes[base][index]
                case_id = f"{base}_{index}"
                windows = {}
                vectors.writerow((case_id, epoch(asof), TF_MINUTES[base]*60))
                valid_frames = 0
                for tf in mapping(base):
                    end = bisect_right(closes[tf], asof)
                    windows[tf] = datasets[tf][max(0, end-LOOKBACK):end]
                    vectors.writerow((TF_MINUTES[tf]*60, len(windows[tf])))
                    for b in windows[tf]:
                        if b.spread_points is None or b.spread_points != int(b.spread_points):
                            raise ValueError("MQL rates need integral observed spread")
                        vectors.writerow((epoch(b.time), *(format(x, ".17g") for x in
                                         (b.open, b.high, b.low, b.close)), b.tick_volume, int(b.spread_points)))
                    try:
                        frame = scan_frame(windows[tf], tf, asof)
                    except ValueError:
                        frame = None
                    valid_frames += frame is not None
                    expected.extend(frame_rows(case_id, tf, frame))
                snapshot, signal = evaluate_unified(windows, base, asof)
                expected.append(row(case_id, "SIGNAL", signal.zone_id, kind=signal.reason if snapshot else "data_unavailable",
                                    direction=signal.direction, lower=signal.lower or 0., upper=signal.upper or 0.,
                                    state=signal.state, depth=signal.target_reference or 0.))
                cases.append({"case_id": case_id, "base": base, "signal": asdict(signal),
                              "valid_frames": valid_frames, "snapshot": asdict(snapshot) if snapshot else None})
                if snapshot:
                    for c in snapshot.confluences:
                        features.writerow(dict(case_id=case_id, signal_utc=asof.isoformat(), base=base,
                                               id=c.id, direction=c.direction, members=";".join(c.members),
                                               kinds=";".join(c.kinds), timeframes=";".join(c.timeframes),
                                               available_utc=c.available_at.isoformat(),
                                               source_event_groups=c.source_event_groups, **asdict(c.geometry)))
    if metadata_hash != sha256_file(metadata_path) or hashes != {tf: sha256_file(p) for tf, p in paths.items()}:
        raise ValueError("source changed during audit")
    if code_hashes != {name: sha256_file(ROOT/name) for name in CODE_FILES}:
        raise ValueError("code changed during audit")
    with (output_dir/"expected.csv").open("x", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(expected)
    summary = {"observations": len(cases), "signal_states": dict(Counter(c["signal"]["state"] for c in cases)),
               "valid_frame_cases": sum(c["valid_frames"] for c in cases),
               "golden_records": len(expected), "market_training": "NOT RUN", "backtest": "NOT RUN",
               "mql_execution": "NOT RUN", "decision": "NO VALIDATED EDGE / NO TRADE"}
    report = {"contract": CONTRACT, "generated_at_utc": datetime.now(timezone.utc),
              "scope": "engineering_only_previously_examined_development_data", **summary,
              "source_metadata_sha256": metadata_hash, "source_sha256": hashes,
              "quality": {tf: asdict(pair[1]) for tf, pair in loaded.items()}, "code_sha256": code_hashes,
              "output_sha256": {name: sha256_file(output_dir/name) for name in ("vectors.csv", "features.csv", "expected.csv")},
              "limitations": ["No labels, fills, quotes, net RR, probabilities or empirical rankings.",
                              "Full CSV validation is distinct from causal per-decision feature access.",
                              "D1 uses fixed broker 24-hour bars; historical session/offset qualification pending.",
                              "Golden comparison covers frames, full zone states and selected signals, not every overlap metric.",
                              "Expected output does not constitute actual MQL execution."], "cases": cases}
    with (output_dir/"audit.json").open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, allow_nan=False, default=lambda v: v.isoformat())
        handle.write("\n")
    return summary


def read_records(path: Path) -> dict:
    records = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != list(FIELDS):
            raise ValueError("golden schema mismatch")
        for item in reader:
            if set(item) != set(FIELDS) or any(v is None for v in item.values()):
                raise ValueError("malformed golden record")
            key = tuple(item[k] for k in ("case_id", "record", "id"))
            if key in records:
                raise ValueError("duplicate golden record")
            for name in FLOAT_FIELDS:
                if item[name] != "":
                    item[name] = float(item[name])
                    if not isfinite(item[name]):
                        raise ValueError("nonfinite golden number")
            records[key] = item
    if not records:
        raise ValueError("empty golden records")
    return records


def compare_records(expected_path: Path, actual_path: Path) -> int:
    if expected_path.resolve() == actual_path.resolve():
        raise ValueError("actual aliases expected")
    expected, actual = read_records(expected_path), read_records(actual_path)
    if expected.keys() != actual.keys():
        raise ValueError(f"record set mismatch: missing={len(expected.keys()-actual.keys())}, extra={len(actual.keys()-expected.keys())}")
    for key, wanted in expected.items():
        for field, value in wanted.items():
            observed = actual[key][field]
            equal = (isclose(value, observed, rel_tol=1e-10, abs_tol=1e-12)
                     if type(value) is float and type(observed) is float else value == observed)
            if not equal:
                raise ValueError(f"golden mismatch {key} {field}: {value!r} != {observed!r}")
    return len(expected)


def verify(directory: Path, actual: Path) -> dict:
    report = json.loads((directory/"audit.json").read_text(encoding="utf-8"))
    if report.get("contract") != CONTRACT:
        raise ValueError("audit contract mismatch")
    for name in ("vectors.csv", "features.csv", "expected.csv"):
        if report["output_sha256"].get(name) != sha256_file(directory/name):
            raise ValueError(f"output hash mismatch: {name}")
    for name in CODE_FILES:
        if report["code_sha256"].get(name) != sha256_file(ROOT/name):
            raise ValueError(f"code hash mismatch: {name}")
    count = compare_records(directory/"expected.csv", actual)
    return {"status": "MATCH", "records": count, "actual_sha256": sha256_file(actual),
            "audit_sha256": sha256_file(directory/"audit.json"),
            "limitation": "CSV equality alone does not authenticate actual MQL execution; retain terminal log provenance."}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("--data-dir", type=Path, required=True)
    b.add_argument("--output-dir", type=Path, required=True)
    v = sub.add_parser("verify")
    v.add_argument("--directory", type=Path, required=True)
    v.add_argument("--actual", type=Path, required=True)
    args = parser.parse_args()
    result = build(args.data_dir, args.output_dir) if args.command == "build" else verify(args.directory, args.actual)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
