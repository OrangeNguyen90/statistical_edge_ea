"""Causal, outcome-blind opportunity reservations for development research."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import isfinite

from .conditional_dataset import ConditionalSample
from .data import Bar
from .patterns import PATTERNS, _atr, signals_at


@dataclass(frozen=True)
class Opportunity:
    signal_time: str
    planned_end_time: str
    pattern: str
    direction: int

    @property
    def key(self) -> tuple[str, str, int]:
        return self.signal_time, self.pattern, self.direction


def _utc(stamp: datetime) -> datetime:
    if not isinstance(stamp, datetime) or stamp.tzinfo is None or stamp.utcoffset() is None:
        raise ValueError("timestamps must be timezone-aware")
    return stamp.astimezone(timezone.utc)


def schedule_opportunities(bars: Iterable[Bar], cutoff: datetime, *,
                           horizon_bars: int = 24) -> tuple[list[Opportunity], dict[str, int]]:
    """Schedule before labeling; even an unlabelable choice reserves its horizon.

    Only 21 candles are retained. Neither next-bar prices, outcome availability
    nor realized exit controls arbitration or the next permitted decision time.
    A future suffix's OHLC is not accessed.
    """
    cutoff = _utc(cutoff)
    if isinstance(horizon_bars, bool) or not isinstance(horizon_bars, int) or horizon_bars < 1:
        raise ValueError("horizon_bars must be a positive integer")
    interval = timedelta(minutes=5)
    horizon = interval * horizon_bars
    window: deque[Bar] = deque(maxlen=21)
    previous = reserved_until = None
    result = []
    diagnostics = dict(visible_bars=0, detected_signals=0, excluded_lookback_gap=0,
                       excluded_zero_atr=0, blocked_overlap_signals=0,
                       simultaneous_signals_suppressed=0, scheduled_decisions=0)
    for bar in bars:
        stamp = _utc(bar.time)
        if stamp + interval > cutoff:
            break
        if previous is not None and stamp <= previous:
            raise ValueError("timestamps duplicate or out of order")
        if (not all(isfinite(v) for v in (bar.open, bar.high, bar.low, bar.close)) or
                bar.low <= 0 or bar.low > min(bar.open, bar.close) or
                bar.high < max(bar.open, bar.close)):
            raise ValueError("invalid closed OHLC")
        previous = stamp
        diagnostics["visible_bars"] += 1
        window.append(bar)
        if len(window) < 21:
            continue
        local = list(window)
        candidates = signals_at(local, 20)
        diagnostics["detected_signals"] += len(candidates)
        if any(right.time - left.time != interval for left, right in zip(local, local[1:])):
            diagnostics["excluded_lookback_gap"] += len(candidates)
            continue
        if _atr(local, 20) <= 0:
            diagnostics["excluded_zero_atr"] += len(candidates)
            continue
        close = stamp + interval
        if reserved_until is not None and close < reserved_until:
            diagnostics["blocked_overlap_signals"] += len(candidates)
            continue
        if not candidates:
            continue
        chosen = min(candidates, key=lambda item: (PATTERNS.index(item.pattern), item.direction))
        reserved_until = close + horizon
        result.append(Opportunity(close.isoformat(), reserved_until.isoformat(),
                                   chosen.pattern, chosen.direction))
        diagnostics["simultaneous_signals_suppressed"] += len(candidates) - 1
        diagnostics["scheduled_decisions"] += 1
    return result, diagnostics


def match_labeled_opportunities(opportunities: list[Opportunity],
                                samples: list[ConditionalSample]) -> tuple[list[ConditionalSample], dict]:
    """No replacement if the preselected opportunity lacks a valid label/context."""
    lookup = {}
    for sample in samples:
        key = (sample.signal_time, sample.pattern, sample.direction)
        if key in lookup:
            raise ValueError("duplicate labeled opportunity identity")
        lookup[key] = sample
    selected = []
    previous_end = None
    for choice in opportunities:
        stamp, end = map(lambda value: _utc(datetime.fromisoformat(value)),
                         (choice.signal_time, choice.planned_end_time))
        if end <= stamp or (previous_end is not None and stamp < previous_end):
            raise ValueError("opportunities overlap or have invalid times")
        previous_end = end
        if choice.key in lookup:
            sample = lookup[choice.key]
            if sample.planned_end_time != choice.planned_end_time:
                raise ValueError("scheduled and labeled maximum horizons differ")
            selected.append(sample)
    return selected, {"scheduled_decisions": len(opportunities),
                       "labeled_decisions": len(selected),
                       "excluded_unlabelable_or_context": len(opportunities) - len(selected)}
