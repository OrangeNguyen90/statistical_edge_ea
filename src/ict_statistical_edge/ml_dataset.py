"""Construct exploratory training examples without reading future price bars.

The cutoff is an exclusive boundary for signal entry and an inclusive boundary
for bar closes. A caller must supply a training cutoff fixed independently of
the outcomes; this module does not select models or establish trading validity.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import isfinite

from .data import Bar, TF_MINUTES
from .patterns import PATTERNS, Signal, _atr, signals_at
from .research import Assumptions, simulate


@dataclass(frozen=True)
class MLSample:
    timeframe: str
    signal_time: str
    entry_time: str
    exit_time: str
    pattern: str
    direction: int
    features: dict[str, float]
    net_r: float
    status: str


@dataclass(frozen=True)
class DatasetBuildResult:
    samples: list[MLSample]
    diagnostics: dict[str, int]


def _utc_iso(value: datetime) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timestamps must be timezone-aware")
    return value.astimezone(timezone.utc).isoformat()


def _features(bars: list[Bar], signal: Signal) -> dict[str, float]:
    """Use only the current closed bar and its 20 predecessors."""
    i = signal.index
    bar = bars[i]
    atr = _atr(bars, i)
    previous = bars[i - 20:i]
    avg_volume = sum(item.tick_volume for item in previous) / 20
    values = {
        "direction": float(signal.direction),
        "body_atr": (bar.close - bar.open) / atr,
        "range_atr": (bar.high - bar.low) / atr,
        "upper_wick_atr": (bar.high - max(bar.open, bar.close)) / atr,
        "lower_wick_atr": (min(bar.open, bar.close) - bar.low) / atr,
        "return_1_atr": (bar.close - bars[i - 1].close) / atr,
        "return_5_atr": (bar.close - bars[i - 5].close) / atr,
        "return_20_atr": (bar.close - bars[i - 20].close) / atr,
        "distance_high_20_atr": (bar.close - max(item.high for item in previous)) / atr,
        "distance_low_20_atr": (bar.close - min(item.low for item in previous)) / atr,
        "atr_fraction": atr / bar.close,
        "volume_ratio_20": bar.tick_volume / avg_volume if avg_volume else 0.0,
    }
    values.update({f"pattern_{name}": float(signal.pattern == name) for name in PATTERNS})
    return values


def build_train_dataset(bars: list[Bar], timeframe: str, assumptions: Assumptions,
                        cutoff: datetime) -> list[MLSample]:
    """Build labels from bars closing by cutoff; never inspect later OHLC values.

    Input must be the ordered, validated UTC series produced by ``load_csv``.
    A full simulation horizon must fit in the visible prefix even if a barrier
    could have been reached sooner, matching the conservative simulator.
    Examples with gaps in their lookback or label path are excluded. Multiple
    distinct signals on the same bar remain separate, dependent observations.
    """
    return build_train_dataset_with_diagnostics(bars, timeframe, assumptions, cutoff).samples


def build_train_dataset_with_diagnostics(bars: list[Bar], timeframe: str,
                                         assumptions: Assumptions,
                                         cutoff: datetime) -> DatasetBuildResult:
    """Return examples and exclusion counts for detecting selection bias.

    Counts only concern signals visible by the cutoff; the sealed suffix is not
    scanned. The incomplete-horizon count includes trades that could have hit
    a barrier early, because the simulator requires the entire horizon.
    """
    if timeframe not in TF_MINUTES:
        raise ValueError(f"unsupported timeframe: {timeframe}")
    _utc_iso(cutoff)
    assumptions.validate()
    interval = timedelta(minutes=TF_MINUTES[timeframe])
    visible: list[Bar] = []
    for bar in bars:
        _utc_iso(bar.time)
        if visible and bar.time <= visible[-1].time:
            raise ValueError("timestamps duplicate or out of order")
        if bar.time + interval > cutoff:
            break
        visible.append(bar)

    samples: list[MLSample] = []
    diagnostics = {"visible_bars": len(visible), "detected_signals": 0,
                   "excluded_lookback_gap": 0, "excluded_zero_atr": 0,
                   "excluded_incomplete_horizon": 0, "excluded_path_gap": 0,
                   "labeled_signals": 0}
    last_gap = -1
    for i, bar in enumerate(visible):
        if i and bar.time - visible[i - 1].time != interval:
            last_gap = i
        if i < 20:
            continue
        for signal in signals_at(visible, i):
            diagnostics["detected_signals"] += 1
            if last_gap > i - 20:
                diagnostics["excluded_lookback_gap"] += 1
                continue
            if _atr(visible, i) <= 0:
                diagnostics["excluded_zero_atr"] += 1
                continue
            if i + assumptions.horizon_bars >= len(visible):
                diagnostics["excluded_incomplete_horizon"] += 1
                continue
            # Inspect timestamps for the whole prespecified horizon before
            # looking at the outcome. Otherwise an early barrier hit could
            # survive a later data gap while a slower trade is discarded.
            if any(visible[j].time - visible[j - 1].time != interval
                   for j in range(i + 1, i + assumptions.horizon_bars + 1)):
                diagnostics["excluded_path_gap"] += 1
                continue
            outcome = simulate(visible, timeframe, signal, assumptions, outcome_cutoff=cutoff)
            if outcome is None:
                raise ValueError("simulator could not produce an eligible outcome")
            if outcome.net_r is None or outcome.entry_time >= cutoff:
                raise ValueError("simulator returned an invalid training outcome")
            features = _features(visible, signal)
            if not isfinite(outcome.net_r) or not all(map(isfinite, features.values())):
                raise ValueError("non-finite training feature or outcome")
            samples.append(MLSample(
                timeframe=timeframe,
                signal_time=_utc_iso(outcome.signal_time),
                entry_time=_utc_iso(outcome.entry_time),
                exit_time=_utc_iso(outcome.exit_time),
                pattern=signal.pattern,
                direction=signal.direction,
                features=features,
                net_r=outcome.net_r,
                status=outcome.status,
            ))
            diagnostics["labeled_signals"] += 1
    return DatasetBuildResult(samples, diagnostics)
