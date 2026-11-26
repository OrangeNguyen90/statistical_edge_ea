"""Command-line entry point for broker-data validation and exploratory research."""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from .data import load_csv
from .research import Assumptions, research

TIMEFRAMES = ("M5", "M15", "H1", "H4", "D1")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ICT candidate research; no order execution")
    parser.add_argument("command", choices=("validate", "research"))
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--symbol", required=True)
    parser.add_argument("--broker-timezone", help="IANA zone for naive broker-server timestamps")
    parser.add_argument("--point", type=float, help="symbol point size, required for research")
    parser.add_argument("--fallback-spread-points", type=float)
    parser.add_argument("--slippage-points-each-side", type=float, default=0.0)
    parser.add_argument("--commission-r-round-turn", type=float, default=0.0)
    parser.add_argument("--stop-atr", type=float, default=1.0)
    parser.add_argument("--reward-risk", type=float, default=2.0)
    parser.add_argument("--horizon-bars", type=int, default=24)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if args.command == "research" and args.point is None:
        parser.error("research requires --point from the broker symbol specification")
    datasets = {}
    source = {}
    for tf in TIMEFRAMES:
        path = args.data_dir / f"{args.symbol}_{tf}.csv"
        bars, quality = load_csv(path, tf, args.broker_timezone, args.symbol)
        datasets[tf] = bars
        source[tf] = {
            "path": str(path.resolve()),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "quality": asdict(quality),
        }
    output = {"symbol": args.symbol, "broker_timezone": args.broker_timezone,
              "sources": source, "validation_status": "NO VALIDATED EDGE"}
    if args.command == "research":
        assumptions = Assumptions(args.point, args.fallback_spread_points,
                                  args.slippage_points_each_side,
                                  args.commission_r_round_turn, args.stop_atr,
                                  args.reward_risk, args.horizon_bars)
        output["research"] = research(datasets, assumptions)
    encoded = json.dumps(output, indent=2, ensure_ascii=False, default=str)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(encoded + "\n", encoding="utf-8")
    else:
        print(encoded)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
