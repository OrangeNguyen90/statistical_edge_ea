"""ICT-ENTRY-001 closed-bar structural adapter. Never authorizes execution.

Inputs are chronological UTC bid bars. D1 means a fixed 24-hour broker bar,
not a qualified exchange session. See docs/ICT_ENTRY_PROTOCOL.md.
"""
from __future__ import annotations

from collections import deque
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
import hashlib
import json
from math import isfinite

from .data import Bar, TF_MINUTES
from .point_in_time import digest
from .signal_runtime import utc

CONTRACT = "ict-entry-v1"
COUNTS = (("H4", 120), ("H1", 120), ("M15", 80), ("M5", 21), ("D1", 1))
FEATURE_SCHEMA = (
    "direction", "h1_atr_over_close", "h1_range_over_atr", "gap_width_over_atr",
    "gap_equilibrium_displacement_over_atr", "gap_age_seconds",
    "trigger_range_over_atr", "signed_trigger_body_over_atr", "prior_day_range_over_atr",
    "signed_sweep_depth_over_atr", "h1_gap_count", "h4_gap_count",
)


def identity(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                    allow_nan=False).encode("utf-8")).hexdigest()


SCHEMA_SHA256 = identity({"version": CONTRACT, "features": FEATURE_SCHEMA})


def number(value: float, *, positive: bool = False) -> float:
    if (type(value) not in (float, int) or not isfinite(value)
            or (positive and value <= 0)):
        raise ValueError("finite numeric value required")
    return value


@dataclass(frozen=True)
class EntryConfig:
    require_latest_bos: bool = True
    max_spread_points: float = 30.0
    minimum_rr: float = 2.0

    def __post_init__(self) -> None:
        if type(self.require_latest_bos) is not bool:
            raise ValueError("BOS switch must be bool")
        number(self.max_spread_points, positive=True)
        if number(self.minimum_rr) < 2:
            raise ValueError("minimum gross RR must be at least two")

    @property
    def sha256(self) -> str:
        return identity({"contract": CONTRACT, "config": asdict(self)})


@dataclass(frozen=True)
class FrameEvidence:
    timeframe: str
    count: int
    first_open: datetime
    available_at: datetime
    gaps: int
    sha256: str


def closed_window(bars: Iterable[Bar], timeframe: str, asof: datetime,
                  count: int) -> tuple[tuple[Bar, ...], FrameEvidence]:
    """Read no OHLC beyond the first unclosed timestamp; never inspect its suffix.

    Validate the observed prefix, retaining only the required trailing window.
    Feed sorted streams; the unseen suffix cannot be certified by this function.
    """
    asof = utc(asof)
    if timeframe not in dict(COUNTS) or type(count) is not int or count < 1:
        raise ValueError("invalid window configuration")
    interval = timedelta(minutes=TF_MINUTES[timeframe])
    visible: deque[Bar] = deque(maxlen=count)
    previous = None
    for bar in bars:
        stamp = utc(bar.time)
        if previous is not None and stamp - previous < interval:
            raise ValueError("unordered_or_overlapping_bars")
        if stamp + interval > asof:
            break
        for value in (bar.open, bar.high, bar.low, bar.close):
            number(value, positive=True)
        if (bar.low > min(bar.open, bar.close) or bar.high < max(bar.open, bar.close)
                or type(bar.tick_volume) is not int or bar.tick_volume < 0):
            raise ValueError("invalid_ohlc_or_volume")
        if number(bar.spread_points) < 0:
            raise ValueError("invalid_spread")
        visible.append(Bar(stamp, bar.open, bar.high, bar.low, bar.close,
                           bar.tick_volume, bar.spread_points))
        previous = stamp
    if len(visible) < count:
        raise ValueError("insufficient_closed_bars")
    window = tuple(visible)
    available = window[-1].time + interval
    if asof - available >= interval or (timeframe == "M5" and available != asof):
        raise ValueError("stale_frame")
    gaps = sum(b.time - a.time != interval for a, b in zip(window, window[1:]))
    if timeframe in ("M5", "M15") and gaps:
        raise ValueError("noncontiguous_frame")
    payload = [[b.time.isoformat(), b.open, b.high, b.low, b.close,
                b.tick_volume, b.spread_points] for b in window]
    evidence = FrameEvidence(timeframe, count, window[0].time, available, gaps,
                             identity({"timeframe": timeframe, "bars": payload}))
    return window, evidence


@dataclass(frozen=True)
class Swing:
    price: float
    opened_at: datetime
    confirmed_at: datetime


@dataclass(frozen=True)
class Structure:
    direction: int
    bos: int
    prior_high: Swing
    high: Swing
    prior_low: Swing
    low: Swing


def _structure(bars: tuple[Bar, ...], timeframe: str) -> Structure | None:
    highs: list[Swing] = []
    lows: list[Swing] = []
    interval = timedelta(minutes=TF_MINUTES[timeframe])
    for i in range(2, len(bars) - 2):
        neighbours = (bars[i-2], bars[i-1], bars[i+1], bars[i+2])
        confirmed = bars[i+2].time + interval
        if all(bars[i].high > b.high for b in neighbours):
            highs.append(Swing(bars[i].high, bars[i].time, confirmed))
        if all(bars[i].low < b.low for b in neighbours):
            lows.append(Swing(bars[i].low, bars[i].time, confirmed))
    if len(highs) < 2 or len(lows) < 2 or highs[-1].price <= lows[-1].price:
        return None
    high, low, ph, pl = highs[-1].price, lows[-1].price, highs[-2].price, lows[-2].price
    direction = 1 if high > ph and low > pl else -1 if high < ph and low < pl else 0
    bos = (1 if bars[-1].close > high and bars[-2].close <= high else
           -1 if bars[-1].close < low and bars[-2].close >= low else 0)
    return Structure(direction, bos, highs[-2], highs[-1], lows[-2], lows[-1])


@dataclass(frozen=True)
class Gap:
    direction: int
    lower: float
    upper: float
    formed_at: datetime


def _untouched_gap(bars: tuple[Bar, ...], direction: int, minimum: float) -> Gap | None:
    for i in range(len(bars)-1, 1, -1):
        lower, upper = ((bars[i-2].high, bars[i].low) if direction == 1
                        else (bars[i].high, bars[i-2].low))
        if upper <= lower or upper - lower < minimum:
            continue
        # Reject overlap, full fill and gap-over invalidation, including equality.
        if any((b.low <= upper and b.high >= lower)
               or (b.low <= lower if direction == 1 else b.high >= upper)
               or (b.close < lower if direction == 1 else b.close > upper)
               for b in bars[i+1:]):
            continue
        return Gap(direction, lower, upper, bars[i].time + timedelta(minutes=15))
    return None


@dataclass(frozen=True)
class FeaturePacket:
    signal_time: datetime
    policy_sha256: str
    schema_sha256: str
    values: tuple[float, ...]
    sources: tuple[FrameEvidence, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "signal_time", utc(self.signal_time))
        digest(self.policy_sha256)
        if self.schema_sha256 != SCHEMA_SHA256:
            raise ValueError("incompatible feature schema")
        if not isinstance(self.values, tuple) or len(self.values) != len(FEATURE_SCHEMA):
            raise ValueError("exact immutable feature vector required")
        for value in self.values:
            number(value)
        if not isinstance(self.sources, tuple) or len(self.sources) != len(COUNTS):
            raise ValueError("all source windows required")
        for source, (tf, count) in zip(self.sources, COUNTS):
            if not isinstance(source, FrameEvidence) or (source.timeframe, source.count) != (tf, count):
                raise ValueError("source window schema mismatch")
            digest(source.sha256)
            available = utc(source.available_at)
            cutoff = self.signal_time - timedelta(minutes=5) if tf == "D1" else self.signal_time
            if not utc(source.first_open) < available <= cutoff:
                raise ValueError("source availability outside decision prefix")
            if type(source.gaps) is not int or source.gaps < 0:
                raise ValueError("invalid source gap count")

    @property
    def sha256(self) -> str:
        return identity({"signal_time": self.signal_time.isoformat(),
                         "policy": self.policy_sha256, "schema": self.schema_sha256,
                         "values": self.values, "sources": [s.sha256 for s in self.sources]})


@dataclass(frozen=True)
class Quote:
    time: datetime
    bid: float
    ask: float
    point: float
    tick_size: float
    stops_level_points: float = 0
    freeze_level_points: float = 0

    def __post_init__(self) -> None:
        object.__setattr__(self, "time", utc(self.time))
        for value in (self.bid, self.ask, self.point, self.tick_size):
            number(value, positive=True)
        if self.ask < self.bid:
            raise ValueError("crossed_quote")
        if min(number(self.stops_level_points), number(self.freeze_level_points)) < 0:
            raise ValueError("negative_broker_distance")


@dataclass(frozen=True)
class Candidate:
    direction: int
    entry: float
    stop: float
    target: float
    gross_rr: float
    quote: Quote
    feature_sha256: str

    @property
    def sha256(self) -> str:
        payload = asdict(self)
        payload["quote"]["time"] = self.quote.time.isoformat()
        return identity(payload)


@dataclass(frozen=True)
class EntryDecision:
    signal_time: datetime
    observed_at: datetime
    policy_sha256: str
    reason: str
    passed: tuple[str, ...]
    frames: tuple[FrameEvidence, ...]
    h4: Structure | None = None
    h1: Structure | None = None
    gap: Gap | None = None
    features: FeaturePacket | None = None
    candidate: Candidate | None = None

    @property
    def execution_allowed(self) -> bool:
        return False


def _round_tick(price: float, tick: float, upward: bool) -> float:
    number(price, positive=True)
    number(tick, positive=True)
    p, t = Decimal(str(price)), Decimal(str(tick))
    result = float((p / t).to_integral_value(rounding=ROUND_CEILING if upward else ROUND_FLOOR) * t)
    return number(result, positive=True)


def evaluate_entry(datasets: Mapping[str, Iterable[Bar]], signal_time: datetime,
                   observed_at: datetime, quote: Quote | None = None,
                   config: EntryConfig | None = None) -> EntryDecision:
    """Return a structural/quote decision with evidence; invalid input fails closed.

    A candidate is research geometry only. Missing data/conditions return explicit
    rejections. Invalid caller time/config/schema raises ValueError, never a signal.
    """
    config = config if config is not None else EntryConfig()
    if not isinstance(config, EntryConfig):
        raise ValueError("validated entry configuration required")
    signal_time, observed_at = utc(signal_time), utc(observed_at)
    if not 0 <= (observed_at - signal_time).total_seconds() <= 120:
        raise ValueError("observation_before_signal_or_delayed")
    if not isinstance(datasets, Mapping) or set(datasets) != set(dict(COUNTS)):
        raise ValueError("missing_or_unexpected_timeframe")
    if quote is not None and not isinstance(quote, Quote):
        raise ValueError("validated quote required")
    frames: list[FrameEvidence] = []
    passed: list[str] = []
    h4 = h1 = gap = features = candidate = None

    def decision(reason: str) -> EntryDecision:
        return EntryDecision(signal_time, observed_at, config.sha256, reason,
                             tuple(passed), tuple(frames), h4, h1, gap, features, candidate)

    windows = {}
    for tf, count in COUNTS:
        # Prior D1 levels must already exist at the trigger's OPEN, including midnight.
        asof = signal_time - timedelta(minutes=5) if tf == "D1" else signal_time
        try:
            windows[tf], evidence = closed_window(datasets[tf], tf, asof, count)
        except ValueError as exc:
            return decision(f"{tf}:{exc}")
        frames.append(evidence)
    passed.append("closed_windows")
    h4, h1 = _structure(windows["H4"], "H4"), _structure(windows["H1"], "H1")
    if h4 is None or h1 is None:
        return decision("unconfirmed_structure")
    if h4.direction == 0 or h4.direction != h1.direction:
        return decision("unaligned_structure")
    passed.append("aligned_structure")
    d = h1.direction
    if config.require_latest_bos and h1.bos != d:
        return decision("awaiting_h1_bos")
    passed.append("h1_bos_policy")
    bars = windows["H1"]
    atr = sum(max(b.high-b.low, abs(b.high-a.close), abs(b.low-a.close))
              for a, b in zip(bars[-15:-1], bars[-14:])) / 14
    if not isfinite(atr) or atr <= 0:
        return decision("invalid_atr")
    gap = _untouched_gap(windows["M15"], d, 0.05 * atr)
    if gap is None:
        return decision("no_aligned_untouched_fvg")
    passed.append("untouched_fvg")
    equilibrium = h1.low.price + (h1.high.price-h1.low.price) / 2
    gap_mid = gap.lower + (gap.upper-gap.lower) / 2
    if d * (gap_mid-equilibrium) > 0:
        return decision("fvg_outside_discount_premium")
    passed.append("discount_premium")
    trigger, before, day = windows["M5"][-1], windows["M5"][-2], windows["D1"][-1]
    if trigger.low < day.low and trigger.high > day.high:
        return decision("ambiguous_dual_sweep")
    sweep = (trigger.low < day.low < trigger.close if d == 1
             else trigger.high > day.high > trigger.close)
    if not sweep:
        return decision("awaiting_prior_day_sweep")
    passed.append("prior_day_sweep")
    if not (trigger.close > before.high if d == 1 else trigger.close < before.low):
        return decision("awaiting_m5_trigger")
    passed.append("m5_trigger")
    sweep_depth = day.low-trigger.low if d == 1 else trigger.high-day.high
    values = (float(d), atr/bars[-1].close, (h1.high.price-h1.low.price)/atr,
              (gap.upper-gap.lower)/atr, (gap_mid-equilibrium)/atr,
              (signal_time-gap.formed_at).total_seconds(), (trigger.high-trigger.low)/atr,
              d*(trigger.close-trigger.open)/atr, (day.high-day.low)/atr,
              d*sweep_depth/atr, float(frames[1].gaps), float(frames[0].gaps))
    if not all(map(isfinite, values)):
        return decision("nonfinite_features")
    features = FeaturePacket(signal_time, config.sha256, SCHEMA_SHA256, values, tuple(frames))
    if quote is None:
        return decision("quote_unavailable")
    if not signal_time <= quote.time <= observed_at or (observed_at-quote.time).total_seconds() > 10:
        return decision("quote_outside_time_budget")
    spread = (quote.ask-quote.bid)/quote.point
    if not isfinite(spread) or spread > config.max_spread_points:
        return decision("spread_above_limit")
    entry = quote.ask if d == 1 else quote.bid
    if not gap.lower <= entry <= gap.upper:
        return decision("quote_outside_gap")
    passed.append("quote")
    raw_stop = min(trigger.low, gap.lower)-quote.tick_size if d == 1 else max(trigger.high, gap.upper)+quote.tick_size
    raw_target = max(h1.high.price, day.high) if d == 1 else min(h1.low.price, day.low)
    try:
        stop = _round_tick(raw_stop, quote.tick_size, d == -1)
        target = _round_tick(raw_target, quote.tick_size, d == -1)
    except ValueError:
        return decision("invalid_tick_geometry")
    risk, reward = d*(entry-stop), d*(target-entry)
    if risk <= 0 or reward <= 0 or not isfinite(risk+reward):
        return decision("invalid_price_geometry")
    rr = reward/risk
    if not isfinite(rr) or rr < config.minimum_rr:
        return decision("gross_rr_below_minimum")
    exit_side = quote.bid if d == 1 else quote.ask
    distance = max(quote.stops_level_points, quote.freeze_level_points) * quote.point
    if (not isfinite(distance) or d*(exit_side-stop) <= 0 or d*(target-exit_side) <= 0
            or min(d*(exit_side-stop), d*(target-exit_side)) < distance):
        return decision("broker_distance_rejected")
    passed.append("price_geometry")
    candidate = Candidate(d, entry, stop, target, rr, quote, features.sha256)
    return decision("structural_candidate_only")
