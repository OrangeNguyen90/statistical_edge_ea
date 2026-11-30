"""Run registered M5-EPISODE-001; no broker connection or trading permission."""

from __future__ import annotations

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
from math import isfinite
from pathlib import Path
import platform
import time
import tracemalloc

import numpy as np

from .conditional_dataset import REQUIRED_TIMEFRAMES, build_conditional_dataset_with_diagnostics
from .conditional_evaluation import evaluate_conditional
from .data import load_csv, scan_csv, sha256_file
from .ml_evaluation import EvaluationWindow
from .opportunities import match_labeled_opportunities, schedule_opportunities
from .research import Assumptions


def neural_progression_gate(evaluation: dict) -> dict:
    """Frozen necessary screening gate; absence/invalid scores always rejects."""
    pooled = evaluation.get("pooled", {})
    learned = pooled.get("logistic_m5_calibrated", {})
    baselines = [pooled.get(name, {}) for name in
                 ("class_frequency", "pattern_direction_frequency")]
    result = {"passed": False, "scope": "preliminary development window only",
              "minimum_relative_score_improvement": 0.01, "minimum_selected_decisions": 100,
              "reason": "missing or invalid preliminary evidence"}
    try:
        values = [float(row[key]) for row in [learned, *baselines]
                  for key in ("log_loss", "multiclass_brier")]
        policy = learned["hypothetical_policy"]
        count, mean = policy["selected_events"], policy["mean_realized_net_r_selected"]
        if (not all(isfinite(value) and value > 0 for value in values) or
                isinstance(count, bool) or not isinstance(count, int) or count < 0 or
                (mean is not None and not isfinite(mean))):
            return result
        checks = {
            "log_loss_improved": learned["log_loss"] <= 0.99 * min(row["log_loss"] for row in baselines),
            "brier_improved": learned["multiclass_brier"] <= 0.99 * min(row["multiclass_brier"] for row in baselines),
            "enough_selected_decisions": count >= 100,
            "positive_selected_mean_net_r": mean is not None and mean > 0,
        }
        result.update(passed=all(checks.values()), checks=checks,
                      reason="all necessary checks passed" if all(checks.values()) else "baseline/return gate failed")
    except (KeyError, TypeError, ValueError, OverflowError):
        pass
    return result


def run(data_dir: Path) -> dict:
    cutoff = datetime(2026, 5, 1, tzinfo=timezone.utc)
    module_dir = Path(__file__).resolve().parent
    project_dir = module_dir.parents[1]
    protocol = project_dir / "docs" / "M5_EPISODE_PROTOCOL.md"
    protocol_hash = sha256_file(protocol)
    metadata_path = data_dir / "EURUSD_source.json"
    metadata_hash = sha256_file(metadata_path)
    metadata = json.loads(metadata_path.read_text(encoding="utf-8-sig"))
    if (metadata.get("symbol") != "EURUSD" or metadata.get("server") != "Exness-MT5Trial6" or
            metadata.get("symbol_specification", {}).get("point") != 0.00001):
        raise ValueError("source differs from the frozen broker protocol")
    datasets, sources = {}, {}
    for tf in REQUIRED_TIMEFRAMES:
        path = data_dir / f"EURUSD_{tf}.csv"
        digest = sha256_file(path)
        expected = metadata.get("timeframes", {}).get(tf, {})
        if digest != expected.get("sha256"):
            raise ValueError(f"{tf}: source hash differs from original metadata")
        tracemalloc.start()
        started = time.perf_counter()
        try:
            quality = scan_csv(path, tf, expected_symbol="EURUSD")
            elapsed = time.perf_counter() - started
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        if (quality.rows != expected.get("rows") or
                quality.first_open_utc != expected.get("first_open_utc") or
                quality.last_open_utc != expected.get("last_open_utc")):
            raise ValueError(f"{tf}: observed coverage differs from source metadata")
        datasets[tf], loaded_quality = load_csv(path, tf, expected_symbol="EURUSD")
        if loaded_quality != quality or sha256_file(path) != digest:
            raise ValueError(f"{tf}: source changed during inspection")
        sources[tf] = {"file": str(path.resolve()), "sha256": digest,
                       "quality_entire_file": asdict(quality), "stream_scan_seconds": elapsed,
                       "stream_scan_peak_tracemalloc_bytes": peak,
                       "measurement_scope": "Python tracked scan allocations, not process RSS or training memory"}

    assumptions = Assumptions(0.00001, None, 2, 0.05, 1, 2, 24)
    # The schedule is fixed on raw causal candidates BEFORE labels are built.
    schedule, schedule_diagnostics = schedule_opportunities(datasets["M5"], cutoff)
    identities = hashlib.sha256()
    for choice in schedule:
        identities.update((json.dumps(asdict(choice), sort_keys=True) + "\n").encode())
    dataset = build_conditional_dataset_with_diagnostics(datasets, assumptions, cutoff)
    samples, matched = match_labeled_opportunities(schedule, dataset.samples)
    if not samples:
        raise ValueError("no scheduled decisions have eligible labels/context")

    preliminary_window = [EvaluationWindow(datetime(2025, 11, 1, tzinfo=timezone.utc),
                                           datetime(2025, 12, 1, tzinfo=timezone.utc))]
    kwargs = {"min_class_events": 1, "include_pattern_direction_baseline": True}
    preliminary = evaluate_conditional(samples, preliminary_window,
                                       model_variants=("logistic_m5",), **kwargs)
    gate = neural_progression_gate(preliminary)
    boundaries = [datetime(2026, month, 1, tzinfo=timezone.utc) for month in range(1, 6)]
    windows = [EvaluationWindow(start, end) for start, end in zip(boundaries, boundaries[1:])]
    variants = ("logistic_m5", "mlp_m5_htf") if gate["passed"] else ("logistic_m5",)
    evaluation = evaluate_conditional(samples, windows, model_variants=variants, **kwargs)
    if sha256_file(protocol) != protocol_hash or sha256_file(metadata_path) != metadata_hash:
        raise ValueError("protocol or source metadata changed during the run")
    for tf, source in sources.items():
        if sha256_file(data_dir / f"EURUSD_{tf}.csv") != source["sha256"]:
            raise ValueError(f"{tf}: source changed during the run")
    return {
        "trial_id": "M5-EPISODE-001", "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "protocol": str(protocol.relative_to(project_dir)), "protocol_sha256": protocol_hash,
        "source_metadata": {"file": str(metadata_path.resolve()), "sha256": metadata_hash},
        "sources": sources, "development_cutoff_utc": cutoff.isoformat(),
        "code_sha256": {path.name: sha256_file(path) for path in sorted(module_dir.glob("*.py"))},
        "environment": {"python": platform.python_version(), "numpy": np.__version__},
        "assumptions": asdict(assumptions), "conditional_dataset": dataset.diagnostics,
        "schedule": {**schedule_diagnostics, "ordered_schedule_sha256": identities.hexdigest(), **matched},
        "preliminary": preliminary, "neural_progression_gate": gate,
        "neural_training": "RAN EXISTING NUMPY MLP" if gate["passed"] else "NOT RUN: preliminary gate rejected",
        "evaluation": evaluation, "decision": "NO VALIDATED EDGE / NO TRADE",
        "execution_mode": "SIGNAL ONLY", "execution_implemented": False,
        "limitations": [
            "Previously examined development history; no fresh holdout and no multiple-testing correction.",
            "Nonoverlap does not make observations independent or verify executable portfolio returns.",
            "Sparse TIMEOUT calibration counts cannot establish probability reliability.",
            "Costs are assumed R/point costs; cash commission, tick order, spreads and fills are unverified.",
            "ECB current-vintage observations do not enter historical training.",
            "CSV scans/hash use bounded memory; label building and model fitting still use RAM.",
            "No distributed/billion-row benchmark, PyTorch training, ONNX, execution parity or demo-forward test.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.output.exists():
        parser.error("output already exists; preserve previous reports")
    try:
        result = run(args.data_dir)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
            stream.write("\n")
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"Experiment failed closed: {exc}\n")
    print("Development report saved to", args.output)
    print(result["decision"], "—", result["neural_training"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
