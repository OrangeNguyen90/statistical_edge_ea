"""Inspect broker-bar coverage and cross-timeframe OHLC reconciliation."""

from __future__ import annotations

import argparse
import json
from datetime import timedelta
from pathlib import Path
from statistics import median

from .data import Bar, TF_MINUTES, load_csv


def gap_profile(bars: list[Bar], timeframe: str) -> dict:
    interval = timedelta(minutes=TF_MINUTES[timeframe])
    gaps = []
    for left, right in zip(bars, bars[1:]):
        if right.time - left.time > interval:
            minutes = (right.time - left.time).total_seconds() / 60
            gaps.append({"after_utc": left.time.isoformat(), "before_utc": right.time.isoformat(),
                         "duration_minutes": minutes, "weekday_start": left.time.weekday()})
    weekend = [g for g in gaps if g["weekday_start"] >= 4 and g["duration_minutes"] >= 24 * 60]
    other = [g for g in gaps if g not in weekend]
    return {"total": len(gaps), "weekend_like": len(weekend), "other": len(other),
            "other_examples": other[:25]}


def spread_profile(bars: list[Bar]) -> dict:
    values = sorted(b.spread_points for b in bars if b.spread_points is not None)
    if not values:
        return {"count": 0}
    def quantile(p: float) -> float:
        return values[round((len(values) - 1) * p)]
    return {"count": len(values), "zero_count": sum(v == 0 for v in values),
            "min_points": values[0], "median_points": median(values),
            "p95_points": quantile(0.95), "p99_points": quantile(0.99),
            "max_points": values[-1]}


def reconcile(child: list[Bar], parent: list[Bar], child_tf: str, parent_tf: str,
              point: float) -> dict:
    """Compare complete aligned lower-timeframe groups with broker HTF candles."""
    child_interval = timedelta(minutes=TF_MINUTES[child_tf])
    parent_interval = timedelta(minutes=TF_MINUTES[parent_tf])
    n = TF_MINUTES[parent_tf] // TF_MINUTES[child_tf]
    if n * TF_MINUTES[child_tf] != TF_MINUTES[parent_tf]:
        raise ValueError("non-integral timeframe ratio")
    lookup = {bar.time: bar for bar in child}
    complete = missing = price_mismatch = volume_mismatch = 0
    examples = []
    for p in parent:
        group = [lookup.get(p.time + k * child_interval) for k in range(n)]
        if any(bar is None for bar in group):
            missing += 1
            continue
        complete += 1
        group = [bar for bar in group if bar is not None]
        expected = (group[0].open, max(b.high for b in group),
                    min(b.low for b in group), group[-1].close)
        actual = (p.open, p.high, p.low, p.close)
        if any(abs(a - b) > point / 2 for a, b in zip(expected, actual)):
            price_mismatch += 1
            if len(examples) < 5:
                examples.append({"time_utc": p.time.isoformat(), "expected": expected, "actual": actual})
        if sum(b.tick_volume for b in group) != p.tick_volume:
            volume_mismatch += 1
    return {"parent_bars": len(parent), "complete_child_groups": complete,
            "missing_child_groups": missing, "price_mismatches": price_mismatch,
            "tick_volume_mismatches": volume_mismatch, "price_examples": examples}


def profile(data_dir: Path, symbol: str, point: float) -> dict:
    if point <= 0:
        raise ValueError("point must be positive")
    datasets = {}
    report = {"symbol": symbol, "point": point, "timeframes": {}, "reconciliation": {}}
    for tf in ("M5", "M15", "H1", "H4", "D1"):
        bars, quality = load_csv(data_dir / f"{symbol}_{tf}.csv", tf, expected_symbol=symbol)
        datasets[tf] = bars
        report["timeframes"][tf] = {"rows": quality.rows, "gaps": gap_profile(bars, tf),
                                    "spread": spread_profile(bars),
                                    "suspect_range_outliers": quality.suspect_range_outliers}
    for child, parent in (("M5", "M15"), ("M15", "H1"), ("H1", "H4"), ("H4", "D1")):
        report["reconciliation"][f"{child}_to_{parent}"] = reconcile(
            datasets[child], datasets[parent], child, parent, point)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Profile MT5 broker bar data")
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--symbol", required=True)
    parser.add_argument("--point", type=float, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    result = profile(args.data_dir, args.symbol, args.point)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
    print("Profile saved to", args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
