"""Run the frozen M5-COND-001 development comparison on local broker CSVs."""

from __future__ import annotations

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform

import numpy as np

from .conditional_dataset import REQUIRED_TIMEFRAMES, build_conditional_dataset_with_diagnostics
from .conditional_evaluation import evaluate_conditional
from .data import load_csv
from .ml_evaluation import EvaluationWindow
from .research import Assumptions


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(data_dir: Path) -> dict:
    """Read source data without connecting to MT5 or enabling any execution."""
    cutoff = datetime(2026, 5, 1, tzinfo=timezone.utc)
    module_dir = Path(__file__).resolve().parent
    project_dir = module_dir.parents[1]
    protocol = project_dir / "docs" / "M5_CONDITIONAL_PROTOCOL.md"
    if not protocol.is_file():
        raise ValueError("frozen experiment protocol is missing")
    metadata_path = data_dir / "EURUSD_source.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8-sig"))
    if metadata.get("symbol") != "EURUSD" or metadata.get("server") != "Exness-MT5Trial6":
        raise ValueError("source does not match the frozen EURUSD broker protocol")
    if metadata.get("symbol_specification", {}).get("point") != 0.00001:
        raise ValueError("symbol point differs from frozen assumptions")
    datasets, sources = {}, {}
    for timeframe in REQUIRED_TIMEFRAMES:
        source = data_dir / f"EURUSD_{timeframe}.csv"
        digest = _hash(source)
        expected = metadata.get("timeframes", {}).get(timeframe, {}).get("sha256")
        if expected != digest:
            raise ValueError(f"{timeframe}: source hash differs from broker metadata")
        datasets[timeframe], quality = load_csv(source, timeframe, expected_symbol="EURUSD")
        sources[timeframe] = {"file": str(source.resolve()), "sha256": digest,
                              "quality_entire_file": asdict(quality)}
    assumptions = Assumptions(0.00001, None, 2, 0.05, 1, 2, 24)
    dataset = build_conditional_dataset_with_diagnostics(datasets, assumptions, cutoff)
    boundaries = [datetime(2026, month, 1, tzinfo=timezone.utc) for month in range(1, 6)]
    windows = [EvaluationWindow(start, end) for start, end in zip(boundaries, boundaries[1:])]
    evaluation = evaluate_conditional(dataset.samples, windows)
    code_names = ("data.py", "patterns.py", "research.py", "ml_dataset.py", "ml_evaluation.py",
                  "block_bootstrap.py", "conditional_dataset.py", "conditional_evaluation.py", "conditional_experiment.py")
    return {"trial_id": "M5-COND-001", "protocol": str(protocol.relative_to(project_dir)),
        "protocol_sha256": _hash(protocol), "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_metadata": {"file": str(metadata_path.resolve()), "sha256": _hash(metadata_path)},
        "sources": sources, "code_sha256": {name: _hash(module_dir / name) for name in code_names},
        "environment": {"python": platform.python_version(), "numpy": np.__version__},
        "development_cutoff_utc": cutoff.isoformat(), "assumptions": asdict(assumptions),
        "dataset": dataset.diagnostics, "evaluation": evaluation,
        "decision": "NO VALIDATED EDGE / NO TRADE", "execution_mode": "SIGNAL ONLY",
        "execution_implemented": False,
        "limitations": ["All source files were validated, but only closed development prefixes build examples.",
            "Source metadata hashes establish local file identity, not independent broker authenticity.",
            "Fixed stop/target/horizon parameters cannot establish a candidate optimizer.",
            "MTF model concatenates causal features; it is not a multi-encoder temporal network.",
            "Cash costs, tick-level labels, fresh holdout, ONNX/MT5 parity and demo validation remain missing."]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="new JSON path; existing reports are preserved")
    args = parser.parse_args(argv)
    if args.output.exists():
        parser.error("output already exists; choose a new path")
    try:
        result = run(args.data_dir)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
            stream.write("\n")
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"Experiment failed closed: {exc}\n")
    print("Development report saved to", args.output)
    print(result["decision"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
