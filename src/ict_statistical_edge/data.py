"""Strict import of broker bid OHLC bars and as-of higher timeframe access."""

from __future__ import annotations

import csv
from bisect import bisect_right
from collections import deque
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
from math import isfinite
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


def sha256_file(path: str | Path) -> str:
    """Hash bulk input without loading the file into memory."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def iter_csv(path: str | Path, timeframe: str, broker_timezone: str | None = None,
             expected_symbol: str | None = None) -> Iterator[Bar]:
    """Stream strict, ordered broker bars with O(1) retained parser state.

    Validation is lazy: exhaust the iterator to certify the entire file.
    No sorting, deduplication, resampling or missing-candle invention occurs.
    """
    if timeframe not in TF_MINUTES:
        raise ValueError(f"unsupported timeframe: {timeframe}")
    tz = ZoneInfo(broker_timezone) if broker_timezone else None
    previous = None
    with Path(path).open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"timestamp", "open", "high", "low", "close", "tick_volume"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError(f"CSV requires columns {sorted(required)}")
        if len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError("CSV has duplicate column names")
        for line, row in enumerate(reader, start=2):
            try:
                if None in row or any(value is None for value in row.values()):
                    raise ValueError("row width differs from header")
                if expected_symbol and row.get("symbol") not in (None, expected_symbol):
                    raise ValueError("symbol differs from requested symbol")
                if row.get("timeframe") not in (None, timeframe):
                    raise ValueError("timeframe differs from requested timeframe")
                stamp = _parse_time(row["timestamp"], tz)
                o, h, l, c = (float(row[k]) for k in ("open", "high", "low", "close"))
                volume = int(row["tick_volume"])
                raw_spread = row.get("spread_points", "")
                spread = float(raw_spread) if raw_spread not in (None, "") else None
                if not all(map(isfinite, (o, h, l, c))) or l <= 0 or l > min(o, c) or h < max(o, c):
                    raise ValueError("invalid OHLC")
                if volume < 0 or (spread is not None and (not isfinite(spread) or spread < 0)):
                    raise ValueError("invalid volume or spread")
                if previous is not None and stamp <= previous:
                    raise ValueError("timestamps duplicate or out of order")
                previous = stamp
                bar = Bar(stamp, o, h, l, c, volume, spread)
            except (ValueError, TypeError, KeyError) as exc:
                raise ValueError(f"{path}:{line}: {exc}") from exc
            yield bar
    if previous is None:
        raise ValueError(f"empty CSV: {path}")


def _consume_csv(path: str | Path, timeframe: str, broker_timezone: str | None,
                 expected_symbol: str | None, *, retain: bool) -> tuple[list[Bar], Quality]:
    bars: list[Bar] = []
    ranges: deque[float] = deque(maxlen=20)
    rows = gaps = missing_spread = zero_volume = suspect_outliers = 0
    first = previous = None
    if timeframe not in TF_MINUTES:
        raise ValueError(f"unsupported timeframe: {timeframe}")
    interval = timedelta(minutes=TF_MINUTES[timeframe])
    for bar in iter_csv(path, timeframe, broker_timezone, expected_symbol):
        if previous is not None and bar.time - previous > interval:
            gaps += 1
        first = bar.time if first is None else first
        previous = bar.time
        rows += 1
        missing_spread += int(bar.spread_points is None)
        zero_volume += int(bar.tick_volume == 0)
        if len(ranges) == 20:
            baseline = median(ranges)
            suspect_outliers += int(baseline > 0 and bar.high - bar.low > 10 * baseline)
        ranges.append(bar.high - bar.low)
        if retain:
            bars.append(bar)
    assert first is not None and previous is not None
    return bars, Quality(rows, gaps, missing_spread, zero_volume, suspect_outliers,
                         first.isoformat(), previous.isoformat())


def scan_csv(path: str | Path, timeframe: str, broker_timezone: str | None = None,
             expected_symbol: str | None = None) -> Quality:
    """Validate/profile an entire export retaining only twenty rolling ranges."""
    return _consume_csv(path, timeframe, broker_timezone, expected_symbol, retain=False)[1]


def load_csv(path: str | Path, timeframe: str, broker_timezone: str | None = None,
             expected_symbol: str | None = None) -> tuple[list[Bar], Quality]:
    """Load validated bars in memory; use scan_csv for bounded-memory profiling."""
    return _consume_csv(path, timeframe, broker_timezone, expected_symbol, retain=True)


def closed_prefix(bars: list[Bar], timeframe: str, asof: datetime) -> list[Bar]:
    """Bars opening before the signal are still hidden until their scheduled close."""
    if timeframe not in TF_MINUTES:
        raise ValueError(f"unsupported timeframe: {timeframe}")
    interval = timedelta(minutes=TF_MINUTES[timeframe])
    last = bisect_right([bar.time + interval for bar in bars], asof)
    return bars[:last]
