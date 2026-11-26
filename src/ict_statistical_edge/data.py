"""Strict import of broker bid OHLC bars and as-of higher timeframe access."""

from __future__ import annotations

import csv
from bisect import bisect_right
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo

TF_MINUTES = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D1": 1440}


@dataclass(frozen=True)
class Bar:
    time: datetime  # UTC opening time
    open: float
    high: float
    low: float
    close: float
    tick_volume: int
    spread_points: float | None


@dataclass(frozen=True)
class Quality:
    rows: int
    gaps: int
    missing_spread: int
    zero_volume: int
    suspect_range_outliers: int
    first_open_utc: str
    last_open_utc: str


def _parse_time(raw: str, broker_tz: ZoneInfo | None) -> datetime:
    value = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if value.tzinfo is None:
        if broker_tz is None:
            raise ValueError("naive broker timestamp requires --broker-timezone")
        a = value.replace(tzinfo=broker_tz, fold=0)
        b = value.replace(tzinfo=broker_tz, fold=1)
        if a.utcoffset() != b.utcoffset():
            raise ValueError(f"ambiguous or nonexistent broker local time: {raw}; export UTC instead")
        if a.astimezone(timezone.utc).astimezone(broker_tz).replace(tzinfo=None) != value:
            raise ValueError(f"nonexistent broker local time: {raw}")
        value = a
    return value.astimezone(timezone.utc)


def load_csv(path: str | Path, timeframe: str, broker_timezone: str | None = None,
             expected_symbol: str | None = None) -> tuple[list[Bar], Quality]:
    """Reject malformed/duplicate/unsorted prices. Report gaps without inventing bars."""
    if timeframe not in TF_MINUTES:
        raise ValueError(f"unsupported timeframe: {timeframe}")
    tz = ZoneInfo(broker_timezone) if broker_timezone else None
    bars: list[Bar] = []
    missing_spread = gaps = zero_volume = suspect_outliers = 0
    interval = timedelta(minutes=TF_MINUTES[timeframe])
    with Path(path).open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"timestamp", "open", "high", "low", "close", "tick_volume"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError(f"CSV requires columns {sorted(required)}")
        for line, row in enumerate(reader, start=2):
            try:
                if expected_symbol and row.get("symbol") not in (None, expected_symbol):
                    raise ValueError("symbol differs from requested symbol")
                if row.get("timeframe") not in (None, timeframe):
                    raise ValueError("timeframe differs from requested timeframe")
                stamp = _parse_time(row["timestamp"], tz)
                o, h, l, c = (float(row[k]) for k in ("open", "high", "low", "close"))
                volume = int(row["tick_volume"])
                raw_spread = row.get("spread_points", "")
                spread = float(raw_spread) if raw_spread not in (None, "") else None
                from math import isfinite
                if not all(map(isfinite, (o, h, l, c))) or l <= 0 or l > min(o, c) or h < max(o, c):
                    raise ValueError("invalid OHLC")
                if volume < 0 or (spread is not None and (not isfinite(spread) or spread < 0)):
                    raise ValueError("invalid volume or spread")
                if bars and stamp <= bars[-1].time:
                    raise ValueError("timestamps duplicate or out of order")
                if bars and stamp - bars[-1].time > interval:
                    gaps += 1
                if spread is None:
                    missing_spread += 1
                if volume == 0:
                    zero_volume += 1
                if len(bars) >= 20:
                    baseline = median(x.high - x.low for x in bars[-20:])
                    if baseline > 0 and h - l > 10 * baseline:
                        suspect_outliers += 1
                bars.append(Bar(stamp, o, h, l, c, volume, spread))
            except (ValueError, TypeError, KeyError) as exc:
                raise ValueError(f"{path}:{line}: {exc}") from exc
    if not bars:
        raise ValueError(f"empty CSV: {path}")
    return bars, Quality(len(bars), gaps, missing_spread, zero_volume, suspect_outliers,
                         bars[0].time.isoformat(), bars[-1].time.isoformat())


def closed_prefix(bars: list[Bar], timeframe: str, asof: datetime) -> list[Bar]:
    """Bars opening before the signal are still hidden until their scheduled close."""
    if timeframe not in TF_MINUTES:
        raise ValueError(f"unsupported timeframe: {timeframe}")
    interval = timedelta(minutes=TF_MINUTES[timeframe])
    last = bisect_right([bar.time + interval for bar in bars], asof)
    return bars[:last]
