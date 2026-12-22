"""Two descriptive signal stages; never a model prediction or order permission.

Closed-zone reaction adapted from ict_engine_ea/Include/ICTSignalResult.mqh.
See docs/UNIFIED_SIGNAL_PROTOCOL.md for source provenance and fixed thresholds.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta

from .confluence import ConfluenceSnapshot, mapping, observe_confluence
from .data import Bar, TF_MINUTES
from .entry import closed_window, number
from .signal_runtime import utc

CONTRACT = "unified-signal-v1"
WATCH_DISTANCE_ATR = .25


def closed_zone_reaction(bar: Bar, asof: datetime, timeframe: str, direction: int,
                         lower: float, upper: float, zone_confirmed: datetime,
                         structure_confirmed: datetime) -> bool:
    """Exact closed-bar adaptation of ICTClosedZoneReaction, no quote/fill claim."""
    try:
        asof, opened = utc(asof), utc(bar.time)
        if (timeframe not in ("M5", "M15") or type(direction) is not int
                or direction not in (-1, 1)
                or opened + timedelta(minutes=TF_MINUTES[timeframe]) != asof
                or utc(zone_confirmed) > opened or utc(structure_confirmed) > opened
                or number(lower, positive=True) >= number(upper, positive=True)):
            return False
        closed_window((bar,), timeframe, asof, 1)
    except (ValueError, TypeError, AttributeError):
        return False
    if bar.low > upper or bar.high < lower or direction * (bar.close-bar.open) <= 0:
        return False
    midpoint = lower + (upper-lower)/2
    return (bar.low > lower and bar.close > midpoint if direction == 1 else
            bar.high < upper and bar.close < midpoint)


@dataclass(frozen=True)
class UnifiedSignal:
    signal_time: datetime
    state: str
    reason: str
    direction: int = 0
    zone_id: str = ""
    lower: float | None = None
    upper: float | None = None
    target_reference: float | None = None
    decision: str = "NO TRADE"
    probability: None = None

    @property
    def execution_allowed(self) -> bool:
        return False


def select_signal(snapshot: ConfluenceSnapshot, trigger: Bar) -> UnifiedSignal:
    """Select deterministically from a validated snapshot produced by the engine."""
    asof = utc(snapshot.signal_time)
    if len(snapshot.frames) != 3:
        raise ValueError("three confluence frames required")
    ltf, mtf, htf = snapshot.frames
    base = ltf.evidence.timeframe
    mapping(base, tuple(f.evidence.timeframe for f in snapshot.frames))
    closed_window((trigger,), base, asof, 1)
    if utc(trigger.time) + timedelta(minutes=TF_MINUTES[base]) != asof:
        raise ValueError("trigger must close exactly at signal time")
    for frame in snapshot.frames:
        age = (asof-utc(frame.evidence.available_at)).total_seconds()
        if not 0 <= age < TF_MINUTES[frame.evidence.timeframe]*60:
            raise ValueError("stale or future snapshot")
    number(ltf.atr, positive=True)
    if (not snapshot.context_aligned or not mtf.structure or not htf.structure
            or mtf.structure.direction == 0
            or mtf.structure.direction != htf.structure.direction):
        return UnifiedSignal(asof, "NO_TRADE", "unaligned_context")
    direction = htf.structure.direction
    candidates = []
    for item in snapshot.confluences:
        g = item.geometry
        if (item.direction == direction and len(set(item.timeframes)) >= 2
                and g.kind in ("EXACT", "NESTED")
                and g.lower is not None and g.upper is not None and g.lower < g.upper):
            distance = max(g.lower-trigger.close, trigger.close-g.upper, 0.)
            if distance <= WATCH_DISTANCE_ATR*ltf.atr:
                candidates.append((distance, item.id, item))
    if not candidates:
        return UnifiedSignal(asof, "NO_TRADE", "no_near_cross_frame_intersection")
    selected = min(candidates, key=lambda item: (item[0], item[1]))[2]
    lower, upper = selected.geometry.lower, selected.geometry.upper
    structure_at = max(s.confirmed_at for f in (mtf, htf)
                       for s in (f.structure.high, f.structure.low))
    target = htf.structure.high.price if direction == 1 else htf.structure.low.price
    target_free = htf.high_taken is False if direction == 1 else htf.low_taken is False
    reaction = closed_zone_reaction(trigger, asof, base, direction, lower, upper,
                                    selected.available_at, structure_at)
    aligned_ltf = bool(ltf.structure and ltf.structure.direction == direction)
    filtered = reaction and aligned_ltf and target_free and direction*(target-trigger.close) > 0
    side = "BUY" if direction == 1 else "SELL"
    reason = ("technical_reaction_only_cost_risk_model_unavailable" if filtered else
              "awaiting_closed_reaction" if not reaction else
              "awaiting_ltf_alignment" if not aligned_ltf else "target_taken_or_not_ahead")
    return UnifiedSignal(asof, ("FILTERED_" if filtered else "WATCH_")+side, reason,
                         direction, selected.id, lower, upper,
                         target if target_free and direction*(target-trigger.close) > 0 else None)


def evaluate_unified(datasets: Mapping[str, Iterable[Bar]], base: str, asof: datetime,
                     custom: tuple[str, str, str] | None = None
                     ) -> tuple[ConfluenceSnapshot | None, UnifiedSignal]:
    """Materialize only closed windows, so generators and future suffixes are safe."""
    asof = utc(asof)
    frames = mapping(base, custom)
    if set(datasets) != set(frames):
        raise ValueError("missing or unexpected timeframe")
    try:
        windows = {tf: closed_window(datasets[tf], tf, asof, 240)[0] for tf in frames}
        snapshot = observe_confluence(windows, base, asof, custom)
        return snapshot, select_signal(snapshot, windows[base][-1])
    except ValueError as exc:
        return None, UnifiedSignal(asof, "BLOCKED", str(exc))
