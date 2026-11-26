"""Export broker OHLC through the official MT5 Python bridge, never sending orders."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from .data import TF_MINUTES


def _utc_date(value: str) -> datetime:
    try:
        return datetime.combine(date.fromisoformat(value), time.min, timezone.utc)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected UTC date YYYY-MM-DD") from exc


def export(symbol: str, start: datetime, end: datetime, output_dir: Path,
           terminal_path: str) -> dict:
    import MetaTrader5 as mt5  # optional dependency; read-only calls below

    if start.tzinfo != timezone.utc or end.tzinfo != timezone.utc or start >= end:
        raise ValueError("start/end must be increasing UTC datetimes")
    if not mt5.initialize(terminal_path, timeout=15000):
        raise RuntimeError(f"MT5 initialize failed: {mt5.last_error()}")
    try:
        terminal = mt5.terminal_info()
        account = mt5.account_info()
        info = mt5.symbol_info(symbol)
        if terminal is None or not terminal.connected or account is None or info is None:
            raise RuntimeError("connected terminal, account and symbol are required")
        if not info.visible and not mt5.symbol_select(symbol, True):
            raise RuntimeError(f"symbol {symbol} unavailable in Market Watch")
        tf_map = {name: getattr(mt5, f"TIMEFRAME_{name}") for name in TF_MINUTES}
        output_dir.mkdir(parents=True, exist_ok=True)
        metadata = {
            "source": "MetaTrader5 Python copy_rates_range",
            "server": account.server,
            "symbol": symbol,
            "terminal_version": mt5.version(),
            "terminal_maxbars": terminal.maxbars,
            "package_version": mt5.__version__,
            "exported_utc": datetime.now(timezone.utc).isoformat(),
            "requested_start_utc": start.isoformat(),
            "requested_end_utc": end.isoformat(),
            "symbol_specification": {
                "point": info.point, "digits": info.digits,
                "trade_tick_size": info.trade_tick_size,
                "trade_tick_value": info.trade_tick_value,
                "trade_contract_size": info.trade_contract_size,
                "volume_min": info.volume_min, "volume_step": info.volume_step,
                "volume_max": info.volume_max,
                "trade_stops_level": info.trade_stops_level,
                "trade_freeze_level": info.trade_freeze_level,
            },
            "timeframes": {},
        }
        for tf in ("M5", "M15", "H1", "H4", "D1"):
            gathered = []
            cursor = start
            while cursor < end:
                chunk_end = min(cursor + timedelta(days=31), end)
                rates = mt5.copy_rates_range(symbol, tf_map[tf], cursor, chunk_end)
                if rates is None or len(rates) == 0:
                    raise RuntimeError(f"{tf}: no rates in {cursor.date()}–{chunk_end.date()}: {mt5.last_error()}")
                for row in rates:
                    stamp = datetime.fromtimestamp(int(row["time"]), timezone.utc)
                    if stamp < cursor or stamp > chunk_end:
                        raise RuntimeError(f"{tf}: MT5 returned out-of-range bar {stamp.isoformat()} ")
                    if stamp < chunk_end:
                        gathered.append(row)
                cursor = chunk_end
            interval = timedelta(minutes=TF_MINUTES[tf])
            # Only bars closed by both the requested end and export time.
            cutoff = min(end, datetime.now(timezone.utc))
            usable = [r for r in gathered if datetime.fromtimestamp(int(r["time"]), timezone.utc) + interval <= cutoff]
            if not usable:
                raise RuntimeError(f"{tf}: no fully closed rates")
            times = [int(r["time"]) for r in usable]
            if any(b <= a for a, b in zip(times, times[1:])):
                raise RuntimeError(f"{tf}: duplicate or unordered bars from MT5")
            path = output_dir / f"{symbol}_{tf}.csv"
            with path.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(("timestamp", "symbol", "timeframe", "open", "high", "low", "close",
                                 "tick_volume", "spread_points", "real_volume"))
                for row in usable:
                    stamp = datetime.fromtimestamp(int(row["time"]), timezone.utc).isoformat()
                    writer.writerow((stamp, symbol, tf, row["open"], row["high"], row["low"],
                                     row["close"], row["tick_volume"], row["spread"], row["real_volume"]))
            metadata["timeframes"][tf] = {
                "rows": len(usable),
                "first_open_utc": datetime.fromtimestamp(int(usable[0]["time"]), timezone.utc).isoformat(),
                "last_open_utc": datetime.fromtimestamp(int(usable[-1]["time"]), timezone.utc).isoformat(),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        (output_dir / f"{symbol}_source.json").write_text(
            json.dumps(metadata, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        return metadata
    finally:
        mt5.shutdown()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only MT5 bar export to UTC CSV")
    parser.add_argument("--symbol", required=True)
    parser.add_argument("--start", type=_utc_date, required=True, help="UTC date YYYY-MM-DD")
    parser.add_argument("--end", type=_utc_date, required=True, help="exclusive research cutoff UTC date")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--terminal-path", default="C:/Program Files/MetaTrader 5/terminal64.exe")
    args = parser.parse_args(argv)
    metadata = export(args.symbol, args.start, args.end, args.output_dir, args.terminal_path)
    print(json.dumps({"server": metadata["server"], "symbol": args.symbol,
                      "timeframes": metadata["timeframes"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
