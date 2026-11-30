"""Causal descriptive context; no forecasts, inferred order books or trading.

D1 operations count observed bars, not a certified exchange-session calendar.
Monthly input must consist of source-certified complete UTC calendar months.
No resampling, rollover adjustment, missing-session fill or outlier removal.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from math import isfinite, sqrt
import random
from statistics import fmean, median, pstdev, stdev
from zoneinfo import ZoneInfo

from .data import Bar
from .point_in_time import digest, utc


def _prices(values: tuple[float, float, float, float]) -> None:
    o, h, l, c = values
    if (any(type(v) not in (int, float) or not isfinite(v) for v in values) or
            l <= 0 or l > min(o, c) or h < max(o, c)):
        raise ValueError("invalid positive-price OHLC; negative-price futures need a separate return contract")


def _daily(bars: list[Bar], asof: datetime, max_age: timedelta) -> list[Bar]:
    asof = utc(asof)
    if not isinstance(max_age, timedelta) or max_age < timedelta(0):
        raise ValueError("invalid maximum candle age")
    visible = []
    previous = None
    for bar in bars:
        stamp = utc(bar.time)
        if previous is not None and stamp - previous < timedelta(days=1):
            raise ValueError("duplicate, unordered or overlapping D1 bars")
        if stamp + timedelta(days=1) > asof:
            break  # Never inspect future OHLC.
        _prices((bar.open, bar.high, bar.low, bar.close))
        visible.append(bar)
        previous = stamp
    if visible and asof - (utc(visible[-1].time) + timedelta(days=1)) > max_age:
        return []
    return visible


def ipda_context(bars: list[Bar], asof: datetime, *,
                 windows: tuple[int, ...] = (20, 40, 60, 80),
                 max_age: timedelta = timedelta(days=1)) -> dict:
    """Range includes latest closed D1 bar; no automatic reversal assumption."""
    if (not isinstance(windows, tuple) or not windows or len(set(windows)) != len(windows)
            or any(type(n) is not int or n < 2 for n in windows)):
        raise ValueError("windows must be distinct integers >= 2")
    visible = _daily(bars, asof, max_age)
    ranges = {}
    for n in windows:
        if len(visible) < n:
            ranges[str(n)] = {"status": "UNAVAILABLE", "reason": "missing_stale_or_short_history"}
            continue
        selected = visible[-n:]
        low, high = min(b.low for b in selected), max(b.high for b in selected)
        span = high - low
        position = (selected[-1].close - low) / span if span else None
        ranges[str(n)] = {"status": "DESCRIPTIVE ONLY" if span else "UNAVAILABLE",
            "reason": None if span else "zero_range", "low": low, "high": high,
            "equilibrium": low + span / 2, "relative_position": position,
            "zone": None if position is None else "premium" if position > 0.5 else "discount" if position < 0.5 else "equilibrium",
            "observed_bars": n,
            "irregular_intervals": sum(b.time - a.time != timedelta(days=1) for a, b in zip(selected, selected[1:])),
            "first_open": utc(selected[0].time).isoformat()}
    adr = fmean(b.high - b.low for b in visible[-5:]) if len(visible) >= 5 else None
    return {"asof": utc(asof).isoformat(), "decision": "NO TRADE",
        "semantics": "observed D1 ranges; exchange sessions and IPDA theory unverified",
        "available_at": (utc(visible[-1].time) + timedelta(days=1)).isoformat() if visible else None,
        "adr5": adr, "adr_semantics": "mean high-low of five closed observed D1 bars; not standard deviation",
        "ranges": ranges}


def relative_strength(datasets: dict[str, list[Bar]], asof: datetime, *, window: int = 20,
                      max_age: timedelta = timedelta(days=1)) -> dict:
    """Rank positive-price, synchronized, same-return-basis series by ROC.

Caller must qualify instrument/roll/currency mapping. Both ranking and
volatility normalization are descriptive. Do not compare futures price ratios
across unqualified roll or negative-price histories.
"""
    if type(window) is not int or window < 2 or not datasets:
        raise ValueError("invalid ranking universe/window")
    selected, excluded = {}, {}
    for symbol, bars in datasets.items():
        if not isinstance(symbol, str) or not symbol.strip():
            raise ValueError("invalid universe symbol")
        visible = _daily(bars, asof, max_age)
        if len(visible) <= window:
            excluded[symbol] = "missing_stale_or_short_history"
        else:
            selected[symbol] = visible[-window - 1:]
    grids = {tuple(utc(b.time) for b in bars) for bars in selected.values()}
    if len(grids) > 1:
        return {"status": "UNAVAILABLE", "reason": "unsynchronized_calendar", "ranking": [],
                "excluded": excluded, "decision": "NO TRADE"}
    ranking = []
    for symbol, bars in selected.items():
        returns = [b.close / a.close - 1 for a, b in zip(bars, bars[1:])]
        roc = bars[-1].close / bars[0].close - 1
        sd = pstdev(returns)
        normalized = roc / (sd * sqrt(window)) if sd else None
        if not all(isfinite(v) for v in (roc, sd)) or normalized is not None and not isfinite(normalized):
            raise ValueError("non-finite derived relative strength")
        ranking.append({"symbol": symbol, "return": roc, "return_std_population": sd,
            "volatility_adjusted_return": normalized,
            "available_at": (utc(bars[-1].time) + timedelta(days=1)).isoformat()})
    ranking.sort(key=lambda row: (-row["return"], row["symbol"]))
    for row in ranking:
        row["rank"] = 1 + sum(other["return"] > row["return"] for other in ranking)
    return {"status": "DESCRIPTIVE ONLY" if len(ranking) >= 2 else "UNAVAILABLE",
        "reason": None if len(ranking) >= 2 else "fewer_than_two_eligible_markets",
        "ranking": ranking, "excluded": excluded, "decision": "NO TRADE",
        "window_observed_intervals": window, "asof": utc(asof).isoformat()}


@dataclass(frozen=True)
class MonthlyBar:
    start: datetime
    end: datetime
    available_at: datetime
    open: float
    high: float
    low: float
    close: float
    source_sha256: str

    def __post_init__(self):
        for name in ("start", "end", "available_at"):
            object.__setattr__(self, name, utc(getattr(self, name)))
        next_month = datetime(self.start.year + (self.start.month == 12),
                              self.start.month % 12 + 1, 1, tzinfo=timezone.utc)
        if (self.start.day != 1 or self.start.time() != time(0) or
                self.end != next_month or self.available_at < self.end):
            raise ValueError("monthly input must cover a complete UTC calendar month")
        _prices((self.open, self.high, self.low, self.close))
        digest(self.source_sha256)


def monthly_seasonality(bars: list[MonthlyBar], asof: datetime, *, month: int,
                        years: int = 5, repetitions: int = 1000, seed: int = 42) -> dict:
    """Completed prior years only; missing years never silently disappear.

Simple IID year-bootstrap bounds are descriptive under exchangeability, not
calibrated trading confidence. No assumption of normally distributed returns.
Only one vintage per month is allowed; resolve revisions upstream as-of first.
"""
    asof = utc(asof)
    if (type(month) is not int or not 1 <= month <= 12 or years not in (5, 10, 15, 20) or
            type(years) is not int or type(repetitions) is not int or repetitions < 100 or type(seed) is not int):
        raise ValueError("invalid seasonality window/bootstrap configuration")
    selected = {}
    for bar in bars:
        if not isinstance(bar, MonthlyBar):
            raise ValueError("invalid monthly bar")
        if bar.end > asof or bar.available_at > asof or bar.start.month != month:
            continue
        year = bar.start.year
        if not asof.year - years <= year < asof.year:
            continue
        if year in selected:
            raise ValueError("duplicate monthly vintage; resolve as-of revisions first")
        selected[year] = bar
    missing = sorted(set(range(asof.year - years, asof.year)) - selected.keys())
    base = {"month": month, "years": years, "asof": asof.isoformat(), "decision": "NO TRADE",
            "observed_years": sorted(selected), "missing_years": missing}
    if missing:
        return {**base, "status": "UNAVAILABLE", "reason": "incomplete_prior_years"}
    selected_bars = [selected[year] for year in sorted(selected)]
    returns = [bar.close / bar.open - 1 for bar in selected_bars]
    if not all(isfinite(value) for value in returns):
        raise ValueError("non-finite monthly return")
    rng = random.Random(seed)
    means = sorted(fmean(rng.choices(returns, k=years)) for _ in range(repetitions))
    first, last = fmean(returns[:years // 2]), fmean(returns[years // 2:])
    stats = {"mean_return": fmean(returns), "median_return": median(returns),
        "positive_frequency": sum(value > 0 for value in returns) / years,
        "return_std_sample": stdev(returns),
        "downside_deviation_zero_target": sqrt(fmean(min(value, 0)**2 for value in returns)),
        "max_adverse_from_month_open": min(0.0, min(b.low / b.open - 1 for b in selected_bars)),
        "max_favorable_from_month_open": max(0.0, max(b.high / b.open - 1 for b in selected_bars)),
        "early_half_mean": first, "late_half_mean": last}
    if any(not isfinite(value) for value in stats.values()):
        raise ValueError("non-finite seasonal statistic")
    return {**base, **stats, "status": "DESCRIPTIVE ONLY",
        "split_half_sign_agreement": (first > 0) - (first < 0) == (last > 0) - (last < 0),
        "descriptive_iid_year_bootstrap_95": [means[int(0.025 * (repetitions - 1))], means[int(0.975 * (repetitions - 1))]],
        "bootstrap_repetitions": repetitions, "seed": seed,
        "available_at": max(b.available_at for b in selected_bars).isoformat(),
        "source_hashes": sorted({b.source_sha256 for b in selected_bars}),
        "limitations": "small dependent year sample; no multiplicity correction, roll audit, outlier deletion or forecast confidence"}


def session_anchor(day: date, local_time: time, zone: str) -> datetime:
    """Resolve a civil anchor; ambiguous/nonexistent DST times fail closed.

This returns a timestamp, never invents a quote at that timestamp.
"""
    if type(day) is not date or not isinstance(local_time, time) or local_time.tzinfo is not None:
        raise ValueError("anchor requires date and naive local time")
    naive = datetime.combine(day, local_time)
    tz = ZoneInfo(zone)
    a, b = naive.replace(tzinfo=tz, fold=0), naive.replace(tzinfo=tz, fold=1)
    if a.utcoffset() != b.utcoffset() or a.astimezone(timezone.utc).astimezone(tz).replace(tzinfo=None) != naive:
        raise ValueError("ambiguous/nonexistent session anchor")
    return a.astimezone(timezone.utc)
