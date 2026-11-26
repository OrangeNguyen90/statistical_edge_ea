"""Causal M5 candidate data with closed higher-timeframe conditioning.

This is exploratory software, not evidence of an edge. Higher-timeframe
momentum uses observed bars, including historical session gaps, rather than
claiming a verified broker trading calendar. Gap counts and candle availability
are retained explicitly. Labels keep the simulator's conservative ambiguity
rule and full planned horizon.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from math import isfinite

from .data import Bar, TF_MINUTES
from .ml_dataset import build_train_dataset_with_diagnostics
from .research import Assumptions


WIN, LOSS, TIMEOUT = 0, 1, 2
OUTCOME_NAMES = ("WIN", "LOSS", "TIMEOUT")
OUTCOME_BY_STATUS = {
    "target": WIN,
    "target_gap": WIN,
    "stop": LOSS,
    "stop_gap": LOSS,
    "ambiguous_stop": LOSS,
    "timeout": TIMEOUT,
}
REQUIRED_TIMEFRAMES = ("M5", "M15", "H1", "H4", "D1")
CONTEXT_TIMEFRAMES = REQUIRED_TIMEFRAMES[1:]
CONTEXT_LOOKBACK = 20


@dataclass(frozen=True)
class ConditionalSample:
    signal_time: str
    entry_time: str
    exit_time: str
    planned_end_time: str
    pattern: str
    direction: int
    features: dict[str, float]
    outcome: int
    net_r: float
    status: str
    ambiguous: bool
    feature_available_at: dict[str, str]


@dataclass(frozen=True)
class ConditionalDatasetResult:
    samples: list[ConditionalSample]
    diagnostics: dict[str, int]


def _utc(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timestamps must be timezone-aware")
    return value.astimezone(timezone.utc)


def _visible_bars(bars: list[Bar], timeframe: str, cutoff: datetime) -> list[Bar]:
    """Validate only the closed prefix; sealed suffix OHLC is never accessed."""
    interval = timedelta(minutes=TF_MINUTES[timeframe])
    visible: list[Bar] = []
    for bar in bars:
        stamp = _utc(bar.time)
        if visible and stamp <= visible[-1].time:
            raise ValueError(f"{timeframe}: timestamps duplicate or out of order")
        if stamp + interval > cutoff:
            break
        prices = (bar.open, bar.high, bar.low, bar.close)
        if (not all(map(isfinite, prices)) or bar.low <= 0 or
                bar.low > min(bar.open, bar.close) or bar.high < max(bar.open, bar.close)):
            raise ValueError(f"{timeframe}: invalid OHLC")
        if (not isinstance(bar.tick_volume, int) or isinstance(bar.tick_volume, bool) or
                bar.tick_volume < 0 or
                (bar.spread_points is not None and
                 (not isfinite(bar.spread_points) or bar.spread_points < 0))):
            raise ValueError(f"{timeframe}: invalid volume or spread")
        visible.append(bar)
    return visible


@dataclass
class _ContextIndex:
    """Close-time lookup and bounded, causal feature caching for one series."""

    bars: list[Bar]
    timeframe: str
    close_times: list[datetime] = field(init=False)
    interval: timedelta = field(init=False)
    cache: dict[int, dict[str, float] | None] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.interval = timedelta(minutes=TF_MINUTES[self.timeframe])
        self.close_times = [bar.time + self.interval for bar in self.bars]

    def at(self, signal_time: datetime) -> tuple[dict[str, float] | None, str, str | None]:
        """Return features, an exclusion reason, and the exact source close."""
        index = bisect_right(self.close_times, signal_time) - 1
        if index < CONTEXT_LOOKBACK:
            return None, "missing", None
        available_at = self.close_times[index]
        if signal_time - available_at > self.interval:
            return None, "stale", available_at.isoformat()
        if index not in self.cache:
            self.cache[index] = self._features(index)
        cached = self.cache[index]
        if cached is None:
            return None, "zero_range", available_at.isoformat()
        features = dict(cached)
        features[f"htf_{self.timeframe.lower()}_age_intervals"] = (
            signal_time - available_at
        ) / self.interval
        return features, "", _utc(available_at).isoformat()

    def _features(self, index: int) -> dict[str, float] | None:
        current = self.bars[index]
        previous = self.bars[index - CONTEXT_LOOKBACK:index]
        mean_range = sum(bar.high - bar.low for bar in previous) / CONTEXT_LOOKBACK
        if not isfinite(mean_range):
            raise ValueError(f"{self.timeframe}: non-finite conditioning scale")
        if mean_range <= 0:
            return None
        prefix = f"htf_{self.timeframe.lower()}_"
        window = self.bars[index - CONTEXT_LOOKBACK:index + 1]
        # These are observed-bar returns. Count historical missing/irregular
        # intervals instead of silently treating them as continuous clock time.
        gaps = sum(right.time - left.time != self.interval
                   for left, right in zip(window, window[1:]))
        values = {
            prefix + "body_range_20": (current.close - current.open) / mean_range,
            prefix + "range_ratio_20": (current.high - current.low) / mean_range,
            prefix + "return_1_range_20": (current.close - self.bars[index - 1].close) / mean_range,
            prefix + "return_5_range_20": (current.close - self.bars[index - 5].close) / mean_range,
            prefix + "return_20_range_20": (current.close - self.bars[index - 20].close) / mean_range,
            prefix + "mean_direction_20": sum(
                (bar.close > bar.open) - (bar.close < bar.open) for bar in previous
            ) / CONTEXT_LOOKBACK,
            prefix + "gap_count_20": float(gaps),
        }
        if not all(map(isfinite, values.values())):
            raise ValueError(f"{self.timeframe}: non-finite conditioning feature")
        return values


def build_conditional_dataset(datasets: dict[str, list[Bar]], assumptions: Assumptions,
                              cutoff: datetime) -> list[ConditionalSample]:
    """Return eligible M5 candidates with fixed execution assumptions."""
    return build_conditional_dataset_with_diagnostics(datasets, assumptions, cutoff).samples


def build_conditional_dataset_with_diagnostics(
    datasets: dict[str, list[Bar]], assumptions: Assumptions, cutoff: datetime,
) -> ConditionalDatasetResult:
    """Build a fixed-schema dataset using fully closed M5/M15/H1/H4/D1 bars.

    Each context requires its chosen candle and 20 preceding observed candles.
    Its latest close must be no more than one timeframe interval old. Historical
    gaps remain disclosed in features and diagnostics; no session calendar is
    inferred. Signal features never include next-open prices or execution-bar
    spreads. The existing M5 builder supplies patterns, quantitative features,
    full-path eligibility checks, and conservative simulated outcomes.

    Original diagnostics describe M5 label eligibility. ``candidate_samples``
    is that labeled population, and the three aggregate context exclusions plus
    ``accepted_samples`` partition it. Per-timeframe exclusions may overlap.
    """
    if set(datasets) != set(REQUIRED_TIMEFRAMES):
        raise ValueError(f"required timeframes: {list(REQUIRED_TIMEFRAMES)}")
    cutoff = _utc(cutoff)
    assumptions.validate()
    if not isinstance(assumptions.horizon_bars, int) or isinstance(assumptions.horizon_bars, bool):
        raise ValueError("horizon_bars must be a positive integer")
    visible = {timeframe: _visible_bars(datasets[timeframe], timeframe, cutoff)
               for timeframe in REQUIRED_TIMEFRAMES}
    base = build_train_dataset_with_diagnostics(visible["M5"], "M5", assumptions, cutoff)
    context = {timeframe: _ContextIndex(visible[timeframe], timeframe)
               for timeframe in CONTEXT_TIMEFRAMES}
    diagnostics = {
        **base.diagnostics,
        "candidate_samples": len(base.samples),
        "excluded_missing_context": 0,
        "excluded_stale_context": 0,
        "excluded_zero_range_context": 0,
        "accepted_samples": 0,
        "accepted_with_htf_gaps": 0,
        "accepted_ambiguous_stops": 0,
    }
    for timeframe in CONTEXT_TIMEFRAMES:
        diagnostics[f"htf_{timeframe.lower()}_visible_bars"] = len(visible[timeframe])
        diagnostics[f"accepted_with_htf_gaps_{timeframe}"] = 0
        for reason in ("missing", "stale", "zero_range"):
            diagnostics[f"excluded_{reason}_context_{timeframe}"] = 0

    samples: list[ConditionalSample] = []
    horizon = timedelta(minutes=TF_MINUTES["M5"] * assumptions.horizon_bars)
    for candidate in base.samples:
        signal_time = _utc(datetime.fromisoformat(candidate.signal_time))
        features = dict(candidate.features)
        available = {"M5": candidate.signal_time}
        reasons: set[str] = set()
        for timeframe, indexed in context.items():
            values, reason, available_at = indexed.at(signal_time)
            if reason:
                diagnostics[f"excluded_{reason}_context_{timeframe}"] += 1
                reasons.add(reason)
                continue
            assert values is not None and available_at is not None
            features.update(values)
            available[timeframe] = available_at
        if reasons:
            reason = next(reason for reason in ("missing", "stale", "zero_range") if reason in reasons)
            diagnostics[f"excluded_{reason}_context"] += 1
            continue
        features.update({
            "stop_atr": float(assumptions.stop_atr),
            "reward_risk": float(assumptions.reward_risk),
            "horizon_bars": float(assumptions.horizon_bars),
        })
        if not all(map(isfinite, features.values())) or not isfinite(candidate.net_r):
            raise ValueError("non-finite conditional feature or outcome")
        if candidate.status not in OUTCOME_BY_STATUS:
            raise ValueError(f"unknown simulated status: {candidate.status}")
        has_gaps = False
        for timeframe in CONTEXT_TIMEFRAMES:
            if features[f"htf_{timeframe.lower()}_gap_count_20"]:
                has_gaps = True
                diagnostics[f"accepted_with_htf_gaps_{timeframe}"] += 1
        diagnostics["accepted_with_htf_gaps"] += int(has_gaps)
        ambiguous = candidate.status == "ambiguous_stop"
        diagnostics["accepted_ambiguous_stops"] += int(ambiguous)
        samples.append(ConditionalSample(
            signal_time=candidate.signal_time,
            entry_time=candidate.entry_time,
            exit_time=candidate.exit_time,
            planned_end_time=(signal_time + horizon).isoformat(),
            pattern=candidate.pattern,
            direction=candidate.direction,
            features=features,
            outcome=OUTCOME_BY_STATUS[candidate.status],
            net_r=candidate.net_r,
            status=candidate.status,
            ambiguous=ambiguous,
            feature_available_at=available,
        ))
        diagnostics["accepted_samples"] += 1
    return ConditionalDatasetResult(samples, diagnostics)
