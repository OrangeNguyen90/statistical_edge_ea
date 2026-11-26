"""Summarize predeclared OHLC screens without opening the final holdout."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def _aggregate(groups: list[tuple[str, dict]]) -> dict:
    count = sum(stats["count"] for _, stats in groups)
    return {
        "observations": count,
        "mean_net_r_approx": round(
            sum(stats["count"] * stats["mean_net_r"] for _, stats in groups) / count, 4
        ) if count else None,
    }


def summarize_reports(paths: list[Path]) -> dict:
    if not paths:
        raise ValueError("at least one screen report is required")
    fingerprint = None
    scenarios = []
    seen = set()
    for path in paths:
        report = json.loads(path.read_text(encoding="utf-8"))
        current = {tf: source["sha256"] for tf, source in report["sources"].items()}
        if fingerprint is None:
            fingerprint = current
        elif current != fingerprint:
            raise ValueError(f"source hashes differ in {path}")
        research = report["research"]
        assumptions = research["assumptions"]
        key = (assumptions["reward_risk"], assumptions["slippage_points_each_side"],
               assumptions["commission_r_round_turn"], assumptions["stop_atr"],
               assumptions["horizon_bars"])
        if key in seen:
            raise ValueError(f"duplicate execution scenario in {path}")
        seen.add(key)
        timeframes = {}
        for tf in ("M5", "M15"):
            source = research["timeframes"][tf]
            groups = [(name, stats) for name, stats in source["groups"].items()
                      if name.startswith("validation|")]
            eligible = [(name, stats) for name, stats in groups if stats["count"] >= 100]
            positive = [(name, stats) for name, stats in eligible
                        if stats["mean_net_r"] > 0]
            small_positive = [(name, stats) for name, stats in groups
                              if stats["count"] < 100 and stats["mean_net_r"] > 0]
            best = max(eligible, key=lambda item: item[1]["mean_net_r"], default=None)
            by_alignment = {}
            for alignment in ("aligned", "opposed", "mixed", "insufficient_or_neutral"):
                selected = [(name, stats) for name, stats in groups
                            if name.rsplit("|", 1)[-1] == alignment]
                by_alignment[alignment] = _aggregate(selected)
            timeframes[tf] = {
                "bars": source["bars"],
                "candidate_signals": source["candidate_signals"],
                "evaluated_signals_before_holdout": source["evaluated_signals"],
                "sealed_holdout_signal_count": source["sealed_holdout_signals"],
                "train_end_utc": source["cut1_utc"],
                "validation_end_utc": source["cut2_utc"],
                "validation_groups": len(groups),
                "groups_with_n_at_least_100": len(eligible),
                "positive_mean_groups_with_n_at_least_100": len(positive),
                "positive_mean_groups_below_100": len(small_positive),
                "validation_all": _aggregate(groups),
                "by_alignment": by_alignment,
                "best_eligible_group": {
                    "name": best[0], "count": best[1]["count"],
                    "mean_net_r": best[1]["mean_net_r"],
                    "profit_factor_net_r": best[1]["profit_factor_net_r"],
                } if best else None,
            }
        scenarios.append({"report": str(path), "assumptions": assumptions,
                          "timeframes": timeframes})
    return {
        "source_sha256": fingerprint,
        "scenarios": scenarios,
        "validation_status": "NO VALIDATED EDGE",
        "holdout_policy": ("Only holdout signal counts are reported. Historical screens may have "
                           "computed outcomes crossing the validation boundary; see the gate report."),
        "method_limit": "Group means are rounded in source reports; pooled means are approximate. Overlapping signals are not independent trades.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare validation screens; holdout stays sealed")
    parser.add_argument("--reports", type=Path, nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    summary = summarize_reports(args.reports)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("Scenario comparison saved to", args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
