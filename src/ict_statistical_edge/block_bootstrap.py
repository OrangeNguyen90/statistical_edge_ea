"""Descriptive fixed-calendar-block bootstrap of event-level net R.

This does not decide whether a strategy has an edge or correct for selection
among strategies. The percentile interval is conditional on the supplied
observations, an approximately stationary and weakly dependent process, and
the chosen block duration. Compare durations; regimes can invalidate these
assumptions. Concurrent events and overlapping holding periods are dependent:
keeping timestamps together and resampling blocks only approximates that
dependence, especially across block boundaries. Input observations are not
necessarily independently executable trades or a portfolio equity curve.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import math
import random
from typing import Iterable


@dataclass(frozen=True)
class BlockBootstrapResult:
    mean_net_r: float
    lower: float
    upper: float
    confidence: float
    observations: int
    blocks: int
    nonempty_blocks: int
    block_duration: timedelta
    repetitions: int
    seed: int


def bootstrap_mean_net_r(
    observations: Iterable[tuple[datetime, float]],
    *,
    block_duration: timedelta,
    repetitions: int = 2000,
    confidence: float = 0.95,
    seed: int = 0,
) -> BlockBootstrapResult:
    """Return event-weighted mean and percentile interval from sampled blocks.

    The first event anchors contiguous, half-open calendar blocks in UTC;
    empty blocks between the first and last event remain in the sample. Draw
    as many blocks as the original contains, with replacement. All events at
    a timestamp are always in the same block; unequal block counts retain
    event weighting, not equal weighting of block means. Fail closed if a
    bootstrap replicate contains no events, instead of conditioning on a
    nonempty sample. Input timestamps must be timezone-aware. The caller must
    select an appropriate duration and provide only eligible outcomes.
    """
    if not isinstance(block_duration, timedelta) or block_duration <= timedelta(0):
        raise ValueError("block_duration must be a positive timedelta")
    if isinstance(repetitions, bool) or not isinstance(repetitions, int) or repetitions < 2:
        raise ValueError("repetitions must be an integer of at least 2")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not math.isfinite(confidence) or not 0 < confidence < 1:
        raise ValueError("confidence must be finite and between 0 and 1")

    events = []
    for time, net_r in observations:
        if not isinstance(time, datetime) or time.tzinfo is None or time.utcoffset() is None:
            raise ValueError("timestamps must be timezone-aware datetimes")
        if isinstance(net_r, bool) or not isinstance(net_r, (int, float)) or not math.isfinite(net_r):
            raise ValueError("net R must be a finite number")
        events.append((time.astimezone(timezone.utc), float(net_r)))
    if not events:
        raise ValueError("at least one observation is required")
    events.sort(key=lambda event: event[0])
    origin = events[0][0]
    block_count = (events[-1][0] - origin) // block_duration + 1
    # Avoid allocating unbounded amounts of memory for sparse or mistaken inputs.
    if block_count > 100_000:
        raise ValueError("too many calendar blocks; review duration and timestamps")
    if block_count * repetitions > 5_000_000:
        raise ValueError("too many bootstrap block draws; review duration and repetitions")
    groups: list[list[float]] = [[] for _ in range(block_count)]
    for time, net_r in events:
        groups[(time - origin) // block_duration].append(net_r)
    nonempty = sum(bool(group) for group in groups)
    if nonempty < 2:
        raise ValueError("at least two nonempty calendar blocks are required")
    sums = [math.fsum(group) for group in groups]
    counts = [len(group) for group in groups]
    rng = random.Random(seed)
    means = []
    for _ in range(repetitions):
        indices = [rng.randrange(block_count) for _ in range(block_count)]
        count = sum(counts[index] for index in indices)
        if count == 0:
            raise ValueError("empty bootstrap replicate; choose a more informative block duration")
        means.append(math.fsum(sums[index] for index in indices) / count)
    means.sort()

    def quantile(probability: float) -> float:
        position = probability * (len(means) - 1)
        lo = math.floor(position)
        hi = math.ceil(position)
        return means[lo] + (means[hi] - means[lo]) * (position - lo)

    tail = (1 - confidence) / 2
    return BlockBootstrapResult(
        mean_net_r=math.fsum(value for _, value in events) / len(events),
        lower=quantile(tail), upper=quantile(1 - tail), confidence=float(confidence),
        observations=len(events), blocks=block_count, nonempty_blocks=nonempty,
        block_duration=block_duration, repetitions=repetitions, seed=seed,
    )
