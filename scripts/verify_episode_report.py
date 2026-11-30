"""Verify saved evidence, matched populations and independently pooled arithmetic.

This does not rerun training or certify broker authenticity, fills or an edge.
Run with PYTHONPATH=src and the project's configured Python interpreter.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta
import json
from math import isclose, isfinite
from pathlib import Path

from ict_statistical_edge.data import sha256_file
from ict_statistical_edge.reference_data import asof_reference


def require(condition, message):
    if not condition:
        raise ValueError(message)


def equal(left, right, message):
    require(isfinite(left) and isfinite(right) and isclose(left, right, rel_tol=1e-11, abs_tol=1e-12), message)


def verify(report: Path, reference_snapshot: Path | None = None) -> dict:
    result = json.loads(report.read_text(encoding="utf-8"))
    project = Path(__file__).resolve().parents[1]
    require(result["trial_id"] == "M5-EPISODE-001", "wrong trial")
    require(sha256_file(project / result["protocol"]) == result["protocol_sha256"], "protocol hash mismatch")
    require(sha256_file(result["source_metadata"]["file"]) == result["source_metadata"]["sha256"],
            "source metadata hash mismatch")
    metadata = json.loads(Path(result["source_metadata"]["file"]).read_text(encoding="utf-8-sig"))
    for tf, source in result["sources"].items():
        require(sha256_file(source["file"]) == source["sha256"] == metadata["timeframes"][tf]["sha256"],
                f"{tf} input hash mismatch")
    for name, digest in result["code_sha256"].items():
        require(sha256_file(project / "src" / "ict_statistical_edge" / name) == digest, f"{name} code hash mismatch")
    schedule = result["schedule"]
    require(schedule["detected_signals"] == sum(schedule[key] for key in (
        "excluded_lookback_gap", "excluded_zero_atr", "blocked_overlap_signals",
        "simultaneous_signals_suppressed", "scheduled_decisions")), "schedule counts do not partition")
    require(schedule["scheduled_decisions"] == schedule["labeled_decisions"] +
            schedule["excluded_unlabelable_or_context"], "label match counts do not partition")

    summary = {}
    for section in ("preliminary", "evaluation"):
        evaluation = result[section]
        good_folds = []
        previous_end = None
        for fold in evaluation["folds"]:
            start, end = map(datetime.fromisoformat, (fold["start"], fold["end"]))
            require(start < end and (previous_end is None or start >= previous_end), "overlapping windows")
            previous_end = end
            cal = datetime.fromisoformat(fold["calibration_start"])
            embargo = timedelta(seconds=evaluation["parameters"]["embargo_seconds"])
            require(datetime.fromisoformat(fold["train_planned_end_cutoff"]) == cal - embargo,
                    "training planned-end cutoff mismatch")
            require(datetime.fromisoformat(fold["calibration_planned_end_cutoff"]) == start - embargo,
                    "calibration planned-end cutoff mismatch")
            for partition in ("train", "calibration", "test"):
                require(sum(fold[partition + "_class_counts"].values()) == fold[partition + "_events"],
                        "class counts do not reconcile")
            if fold["status"] == "DEVELOPMENT ONLY":
                good_folds.append(fold)
        model_summary = {}
        for name, pooled in evaluation["pooled"].items():
            records = []
            for fold in good_folds:
                if name in ("class_frequency", "pattern_direction_frequency"):
                    row = fold["models"][name]["forecast"]
                else:
                    variant, version = name.rsplit("_", 1)
                    row = fold["models"][variant][version]
                records.append(row)
            count = sum(row["events"] for row in records)
            require(count == pooled["events"] and count == sum(fold["test_events"] for fold in good_folds),
                    "pooled populations differ")
            for metric in ("log_loss", "multiclass_brier"):
                equal(sum(row["events"] * row[metric] for row in records) / count, pooled[metric],
                      f"{name} weighted {metric} mismatch")
            equal(sum(pooled["mean_probability"].values()), 1, "probability sum mismatch")
            for label in ("WIN", "LOSS", "TIMEOUT"):
                require(sum(row["observed_counts"][label] for row in records) == pooled["observed_counts"][label],
                        "pooled label counts mismatch")
                require(sum(bucket["count"] for bucket in pooled["classwise_reliability"][label]) == count,
                        "reliability populations mismatch")
            selected = sum(row["hypothetical_policy"]["selected_events"] for row in records)
            policy = pooled["hypothetical_policy"]
            require(selected == policy["selected_events"], "selected counts mismatch")
            if selected:
                mean = sum(row["hypothetical_policy"]["selected_events"] *
                           (row["hypothetical_policy"]["mean_realized_net_r_selected"] or 0)
                           for row in records) / selected
                equal(mean, policy["mean_realized_net_r_selected"], "weighted selected net R mismatch")
            else:
                require(policy["mean_realized_net_r_selected"] is None, "empty selection must have null mean")
            model_summary[name] = {"events": count, "log_loss": pooled["log_loss"],
                "brier": pooled["multiclass_brier"], "selected": selected,
                "mean_selected_net_r": policy["mean_realized_net_r_selected"]}
        summary[section] = model_summary
    pre = result["preliminary"]["pooled"]
    learned = pre.get("logistic_m5_calibrated")
    independent_gate = False
    if learned:
        policy = learned["hypothetical_policy"]
        independent_gate = all(learned[metric] <= .99 * min(pre[name][metric] for name in (
            "class_frequency", "pattern_direction_frequency")) for metric in ("log_loss", "multiclass_brier"))
        independent_gate = (independent_gate and policy["selected_events"] >= 100 and
                            policy["mean_realized_net_r_selected"] is not None and
                            policy["mean_realized_net_r_selected"] > 0)
    require(result["neural_progression_gate"]["passed"] == independent_gate, "independent gate mismatch")
    if not independent_gate:
        require(all(not name.startswith("mlp") for name in result["evaluation"]["pooled"]),
                "MLP ran after rejected gate")
    require(result["execution_mode"] == "SIGNAL ONLY" and result["execution_implemented"] is False and
            result["decision"] == "NO VALIDATED EDGE / NO TRADE", "execution/decision gate changed")
    if reference_snapshot:
        manifest = json.loads((reference_snapshot / "manifest.json").read_text())
        cutoff = datetime.fromisoformat(result["development_cutoff_utc"])
        require(asof_reference(reference_snapshot, cutoff) is None, "ECB vintage leaks into historical cutoff")
        available = datetime.fromisoformat(manifest["available_at_utc"])
        require(asof_reference(reference_snapshot, available - timedelta(microseconds=1)) is None,
                "ECB snapshot visible before retrieval/import")
        observation = asof_reference(reference_snapshot, available)
        summary["reference_snapshot"] = {"manifest_sha256": sha256_file(reference_snapshot / "manifest.json"),
            "rows": manifest["rows"], "available_at_utc": manifest["available_at_utc"],
            "last_observed_date": observation.observed_date.isoformat() if observation else None,
            "usd_per_eur": observation.usd_per_eur if observation else None}
    return {"status": "verified within saved-evidence scope", "report_sha256": sha256_file(report),
            "summary": summary, "limits": "No independent raw-label reconstruction, fill verification or edge certification."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--reference-snapshot", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.report, args.reference_snapshot), indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"Evidence verification failed: {exc}\n")
