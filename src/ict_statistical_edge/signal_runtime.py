"""Closed-bar observer contract shared with MQL5; never authorizes orders.

This is an engineering port of existing detectors, not a validated strategy.
Input sequences must be chronological. A sealed suffix is never read beyond
the first unclosed timestamp. Context gaps are disclosed, not synthesized.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import isfinite

from .data import Bar, TF_MINUTES
from .patterns import PATTERNS, signals_at

CONTRACT = "mtf-observer-v1"


def utc(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timezone-aware timestamp required")
    result = value.astimezone(timezone.utc)
    if result.microsecond or result.timestamp() <= 0:
        raise ValueError("positive whole-second UTC timestamp required")
    return result


@dataclass(frozen=True)
class RuntimeConfig:
    base: str = "M5"
    contexts: tuple[str, ...] = ("M15", "H1", "H4", "D1")
    max_delay_seconds: int = 120
    mode: str = "SIGNAL ONLY"

    def __post_init__(self) -> None:
        if not isinstance(self.contexts, tuple) or len(self.contexts) != 4:
            raise ValueError("exactly four context timeframes required")
        frames = (self.base,) + self.contexts
        if any(tf not in TF_MINUTES for tf in frames):
            raise ValueError("unsupported timeframe")
        minutes = [TF_MINUTES[tf] for tf in frames]
        if len(set(minutes)) != 5 or minutes != sorted(minutes):
            raise ValueError("timeframes must be distinct and ascending")
        if (type(self.max_delay_seconds) is not int
                or not 0 < self.max_delay_seconds < minutes[0] * 60):
            raise ValueError("delay must be positive and shorter than base timeframe")
        if self.mode != "SIGNAL ONLY":
            raise ValueError("auto trading unavailable: NO VALIDATED EDGE")


@dataclass(frozen=True)
class FrameObservation:
    available_at: datetime
    direction: int
    gaps: int
    candidate_mask: int


def frame_observation(bars: list[Bar], timeframe: str, asof: datetime,
                      *, base: bool) -> FrameObservation:
    """Validate only visible input, then evaluate the bounded trailing window."""
    asof = utc(asof)
    if timeframe not in TF_MINUTES or type(base) is not bool:
        raise ValueError("invalid frame configuration")
    interval = timedelta(minutes=TF_MINUTES[timeframe])
    visible: list[Bar] = []
    previous = None
    for bar in bars:
        stamp = utc(bar.time)
        if previous is not None and stamp - previous < interval:
            raise ValueError("unordered or overlapping bars")
        if stamp + interval > asof:
            break
        prices = (bar.open, bar.high, bar.low, bar.close)
        if (any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in prices)
                or not all(map(isfinite, prices)) or bar.low <= 0
                or bar.low > min(bar.open, bar.close) or bar.high < max(bar.open, bar.close)):
            raise ValueError("invalid OHLC")
        if (type(bar.tick_volume) is not int or bar.tick_volume < 0
                or isinstance(bar.spread_points, bool)
                or not isinstance(bar.spread_points, (int, float))
                or not isfinite(bar.spread_points) or bar.spread_points < 0):
            raise ValueError("invalid volume or missing/invalid spread")
        visible.append(bar)
        previous = stamp
    required = 21 if base else 20
    if len(visible) < required:
        raise ValueError("insufficient closed bars")
    window = visible[-required:]
    available = utc(window[-1].time) + interval
    if asof - available >= interval or (base and available != asof):
        raise ValueError("stale frame")
    gaps = sum(right.time - left.time != interval for left, right in zip(window, window[1:]))
    if base and gaps:
        raise ValueError("base history gap")
    short = sum(bar.close for bar in window[-10:]) / 10
    long = sum(bar.close for bar in window[-20:]) / 20
    if not isfinite(short) or not isfinite(long):
        raise ValueError("non-finite derived mean")
    mask = 0
    if base:
        # Guard derived arithmetic as well as finite input prices.
        if not isfinite(sum(bar.high for bar in window)):
            raise ValueError("non-finite derived range")
        for signal in signals_at(window, 20):
            mask |= 1 << (2 * PATTERNS.index(signal.pattern) + (signal.direction < 0))
    return FrameObservation(available, (short > long) - (short < long), gaps, mask)


@dataclass(frozen=True)
class Observation:
    signal_time: datetime
    observed_at: datetime
    frames: dict[str, FrameObservation]

    @property
    def execution_allowed(self) -> bool:
        return False


def observe(datasets: dict[str, list[Bar]], signal_time: datetime,
            observed_at: datetime, config: RuntimeConfig | None = None) -> Observation:
    config = config if config is not None else RuntimeConfig()
    if not isinstance(config, RuntimeConfig):
        raise ValueError("validated runtime configuration required")
    signal_time, observed_at = utc(signal_time), utc(observed_at)
    if not 0 <= (observed_at - signal_time).total_seconds() <= config.max_delay_seconds:
        raise ValueError("observation before close or delayed")
    if set(datasets) != {config.base, *config.contexts}:
        raise ValueError("missing or unexpected timeframe")
    frames = {tf: frame_observation(datasets[tf], tf, signal_time, base=tf == config.base)
              for tf in (config.base,) + config.contexts}
    return Observation(signal_time, observed_at, frames)
