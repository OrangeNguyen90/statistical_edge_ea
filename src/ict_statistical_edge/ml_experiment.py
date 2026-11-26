"""Run the fixed, development-only EURUSD M15 experiment in the protocol."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from .data import load_csv
from .ml_dataset import build_train_dataset_with_diagnostics
from .ml_evaluation import EvaluationWindow, evaluate_walk_forward
from .research import Assumptions


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(source: Path) -> dict:
    """Run fixed settings; all outputs are exploratory and non-trading."""
    cutoff = datetime(2026, 5, 1, tzinfo=timezone.utc)
    boundaries = [datetime(2026, month, 1, tzinfo=timezone.utc) for month in range(1, 6)]
    assumptions = Assumptions(0.00001, None, 2, 0.05, 1, 2, 24)
    bars, quality = load_csv(source, "M15", expected_symbol="EURUSD")
    dataset = build_train_dataset_with_diagnostics(bars, "M15", assumptions, cutoff)
    windows = [EvaluationWindow(start, end) for start, end in zip(boundaries, boundaries[1:])]
    evaluation = evaluate_walk_forward(dataset.samples, windows, max_label_horizon=timedelta(minutes=15 * 24),
                                       epochs=80, learning_rate=0.03, seed=42)
    module_dir = Path(__file__).resolve().parent
    code_paths = [module_dir / name for name in
                  ("data.py", "patterns.py", "research.py", "ml_dataset.py", "ml_evaluation.py", "ml_experiment.py")]
    return {
        "protocol": "docs/ML_EXPERIMENT_PROTOCOL.md",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": {"file": str(source.resolve()), "sha256": _hash(source),
                   "symbol": "EURUSD", "timeframe": "M15", "quality_entire_file": asdict(quality)},
        "code_sha256": {path.name: _hash(path) for path in code_paths},
        "environment": {"python": platform.python_version(), "numpy": np.__version__},
        "development_cutoff_utc": cutoff.isoformat(),
        "assumptions": asdict(assumptions),
        "dataset": dataset.diagnostics,
        "evaluation": evaluation,
        "decision": "NO VALIDATED EDGE / NO TRADE",
        "limitations": ["Exploratory development data have been studied previously.",
                        "Overlapping events are not a portfolio; net R includes assumed costs.",
                        "Fresh holdout, real ticks, verified costs and forward testing remain necessary."],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="EURUSD_M15.csv")
    parser.add_argument("--output", required=True, type=Path, help="new JSON report path")
    args = parser.parse_args(argv)
    if args.output.exists():
        parser.error("output already exists; choose a new path to preserve the previous report")
    result = run(args.source)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print("Exploratory report saved to", args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
