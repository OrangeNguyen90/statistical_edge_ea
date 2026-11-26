"""Conservative OHLC screening. These results cannot validate a live trading edge."""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from math import isfinite, sqrt
from statistics import mean, median

from .data import Bar, TF_MINUTES
from .patterns import Signal, _atr, detect


@dataclass(frozen=True)
class Assumptions:
    point: float
    fallback_spread_points: float | None
    slippage_points_each_side: float
    commission_r_round_turn: float
    stop_atr: float
    reward_risk: float
    horizon_bars: int

    def validate(self) -> None:
        values = (self.point, self.slippage_points_each_side, self.commission_r_round_turn,
                  self.stop_atr, self.reward_risk)
        if (not all(isfinite(value) for value in values) or
            (self.fallback_spread_points is not None and not isfinite(self.fallback_spread_points)) or
            self.point <= 0 or self.slippage_points_each_side < 0 or
            self.commission_r_round_turn < 0 or self.stop_atr <= 0 or
            self.reward_risk <= 0 or self.horizon_bars < 1 or
            (self.fallback_spread_points is not None and self.fallback_spread_points < 0)):
            raise ValueError("invalid execution assumptions")


@dataclass(frozen=True)
class Outcome:
    pattern: str
    direction: int
    signal_time: datetime
    entry_time: datetime
    exit_time: datetime
    status: str
    net_r: float | None
    alignment: str


def _spread(bar: Bar, assumptions: Assumptions) -> float:
    points = bar.spread_points if bar.spread_points is not None else assumptions.fallback_spread_points
    if points is None:
        raise ValueError("spread missing; provide explicit fallback or re-export with spread_points")
    return points * assumptions.point


class HTFBias:
    """Rolling direction from fully closed HTF bars, indexed by their close time."""

    def __init__(self, bars: list[Bar], timeframe: str):
        duration = timedelta(minutes=TF_MINUTES[timeframe])
        self.close_times = [b.time + duration for b in bars]
        total = 0.0
        sums = [0.0]
        for bar in bars:
            total += bar.close
            sums.append(total)
        self.biases = [0] * (len(bars) + 1)
        for n in range(20, len(bars) + 1):
            short = (sums[n] - sums[n - 10]) / 10
            long = (sums[n] - sums[n - 20]) / 20
            self.biases[n] = (short > long) - (short < long)

    def at(self, asof: datetime) -> int:
        return self.biases[bisect_right(self.close_times, asof)]


def alignment(direction: int, asof: datetime, biases: dict[str, HTFBias]) -> str:
    values = [bias.at(asof) for bias in biases.values()]
    if len(values) not in (3, 4) or 0 in values:
        return "insufficient_or_neutral"
    if all(value == direction for value in values):
        return "aligned"
    if all(value == -direction for value in values):
        return "opposed"
    return "mixed"


def simulate(bars: list[Bar], timeframe: str, signal: Signal,
             assumptions: Assumptions, mtf_alignment: str = "unavailable",
             *, outcome_cutoff: datetime | None = None) -> Outcome | None:
    """Enter next open only when the full planned horizon is observable.

    Check continuity and cutoff using timestamps before inspecting prices. An
    early barrier hit cannot make an otherwise incomplete horizon eligible.
    Both barriers within one OHLC bar still resolve pessimistically as a stop;
    that convention is not observed first-touch ordering.
    """
    assumptions.validate()
    i = signal.index
    last = i + assumptions.horizon_bars
    if last >= len(bars) or i < 14:
        return None
    interval = timedelta(minutes=TF_MINUTES[timeframe])
    for j in range(i + 1, last + 1):
        if outcome_cutoff is not None and bars[j].time + interval > outcome_cutoff:
            return None
        if bars[j].time - bars[j - 1].time != interval:
            return None  # incomplete planned path, independent of realized exit
    risk = _atr(bars, i) * assumptions.stop_atr
    if risk <= 0:
        return None
    entry_bar = bars[i + 1]
    spread = _spread(entry_bar, assumptions)
    slip = assumptions.slippage_points_each_side * assumptions.point
    direction = signal.direction
    entry = entry_bar.open + (spread if direction == 1 else 0) + direction * slip
    stop = entry - direction * risk
    target = entry + direction * risk * assumptions.reward_risk
    exit_price = 0.0
    status = "timeout"
    exit_bar = entry_bar
    for j in range(i + 1, last + 1):
        bar = bars[j]
        ask = _spread(bar, assumptions)
        open_exit = bar.open if direction == 1 else bar.open + ask
        high_exit = bar.high if direction == 1 else bar.high + ask
        low_exit = bar.low if direction == 1 else bar.low + ask
        stop_at_open = open_exit <= stop if direction == 1 else open_exit >= stop
        target_at_open = open_exit >= target if direction == 1 else open_exit <= target
        stop_in_bar = low_exit <= stop if direction == 1 else high_exit >= stop
        target_in_bar = high_exit >= target if direction == 1 else low_exit <= target
        if stop_at_open:
            status, exit_price = "stop_gap", open_exit
        elif target_at_open:
            status, exit_price = "target_gap", target
        elif stop_in_bar:
            status = "ambiguous_stop" if target_in_bar else "stop"
            exit_price = stop
        elif target_in_bar:
            status, exit_price = "target", target
        if status != "timeout":
            exit_bar = bar
            break
        exit_bar = bar
    if status == "timeout":
        exit_price = exit_bar.close + (0 if direction == 1 else _spread(exit_bar, assumptions))
    exit_price -= direction * slip
    net_r = direction * (exit_price - entry) / risk - assumptions.commission_r_round_turn
    return Outcome(signal.pattern, direction, bars[i].time + interval, entry_bar.time,
                   exit_bar.time + interval, status, net_r, mtf_alignment)


def _wilson(wins: int, decided: int) -> tuple[float, float] | None:
    if decided == 0:
        return None
    z = 1.959963984540054
    p = wins / decided
    denominator = 1 + z * z / decided
    center = (p + z * z / (2 * decided)) / denominator
    half = z * sqrt(p * (1 - p) / decided + z * z / (4 * decided * decided)) / denominator
    return round(center - half, 4), round(center + half, 4)


def summarize(outcomes: list[Outcome]) -> dict:
    """Describe OHLC-policy outcomes, not calibrated trading probabilities.

    WIN means a target barrier event and LOSS a stop barrier event, including
    pessimistically resolved ambiguous bars. Profitable timeouts remain TIMEOUT.
    The legacy TP metric and Wilson interval condition on a barrier being hit.
    Wilson intervals are descriptive and do not account for event dependence.
    """
    values = [o.net_r for o in outcomes if o.net_r is not None]
    wins = sum(v > 0 for v in values)
    losses = sum(v < 0 for v in values)
    targets = sum(o.status in ("target", "target_gap") for o in outcomes)
    stops = sum(o.status in ("stop", "stop_gap", "ambiguous_stop") for o in outcomes)
    timeouts = sum(o.status == "timeout" for o in outcomes)
    decided = targets + stops
    total = decided + timeouts
    if total != len(outcomes):
        raise ValueError("unknown outcome status")
    conditional_tp = round(targets / decided, 4) if decided else None
    conditional_wilson = _wilson(targets, decided)
    gross_win = sum(v for v in values if v > 0)
    gross_loss = -sum(v for v in values if v < 0)
    equity = peak = drawdown = 0.0
    for value in values:
        equity += value
        peak = max(peak, equity)
        drawdown = max(drawdown, peak - equity)
    return {
        "count": len(values), "wins": wins, "losses": losses,
        "targets": targets, "stops": stops,
        "timeouts": timeouts,
        "ambiguous_stops": sum(o.status == "ambiguous_stop" for o in outcomes),
        "p_win": targets / total if total else None,
        "p_loss": stops / total if total else None,
        "p_timeout": timeouts / total if total else None,
        "probability_events": total,
        "p_tp_before_sl_conditional_on_barrier": conditional_tp,
        "wilson_95_tp_before_sl_conditional_on_barrier": conditional_wilson,
        "p_tp_before_sl": conditional_tp,
        "wilson_95_tp_before_sl": conditional_wilson,
        "probability_semantics": ("p_win/p_loss/p_timeout are unconditional OHLC-policy frequencies; "
                                  "ambiguous bars count as LOSS, not observed SL-first events. "
                                  "p_tp_before_sl and wilson_95_tp_before_sl are legacy conditional "
                                  "aliases given a barrier hit; Wilson ignores event dependence."),
        "profitable_fraction_all": round(wins / len(values), 4) if values else None,
        "average_winner_net_r": round(gross_win / wins, 4) if wins else None,
        "average_loser_net_r": round(-gross_loss / losses, 4) if losses else None,
        "mean_net_r": round(mean(values), 4) if values else None,
        "median_net_r": round(median(values), 4) if values else None,
        "profit_factor_net_r": round(gross_win / gross_loss, 4) if gross_loss else None,
        "max_drawdown_r": round(drawdown, 4),
        "evidence": "INSUFFICIENT EVIDENCE" if len(values) < 100 else "EXPLORATORY OHLC ONLY",
    }


def research(datasets: dict[str, list[Bar]], assumptions: Assumptions) -> dict:
    required = {"M5", "M15", "H1", "H4", "D1"}
    if set(datasets) != required:
        raise ValueError(f"required timeframes: {sorted(required)}")
    assumptions.validate()
    biases = {tf: HTFBias(datasets[tf], tf) for tf in ("H1", "H4", "D1")}
    m15_bias = HTFBias(datasets["M15"], "M15")
    result: dict = {"method": "bid OHLC, next open, both hit => stop, no tick-order claim",
                    "assumptions": asdict(assumptions), "timeframes": {}}
    for tf in ("M5", "M15"):
        bars = datasets[tf]
        interval = timedelta(minutes=TF_MINUTES[tf])
        recent_break = []
        last_break = -1
        for index, bar in enumerate(bars):
            if index and bar.time - bars[index - 1].time != interval:
                last_break = index
            recent_break.append(last_break)
        start, end = bars[0].time, bars[-1].time
        cut1 = start + (end - start) * 0.6
        cut2 = start + (end - start) * 0.8
        outcomes = []
        candidate_count = sealed = excluded_boundary = 0
        for signal in detect(bars):
            if recent_break[signal.index] > signal.index - 20:
                continue  # pattern lookback crosses an unobserved interval
            candidate_count += 1
            close_time = bars[signal.index].time + timedelta(minutes=TF_MINUTES[tf])
            if close_time >= cut2:
                sealed += 1
                continue
            partition_cutoff = cut1 if close_time < cut1 else cut2
            if close_time + interval * assumptions.horizon_bars > partition_cutoff:
                excluded_boundary += 1
                continue  # purge full planned horizon before observing the exit
            context = {**biases, "M15": m15_bias} if tf == "M5" else biases
            outcome = simulate(bars, tf, signal, assumptions,
                               alignment(signal.direction, close_time, context),
                               outcome_cutoff=partition_cutoff)
            if outcome is not None:
                outcomes.append(outcome)
        # Calendar split; full planned horizons crossing a boundary are purged,
        # regardless of their realized exits. The previously examined holdout
        # is development data; a future final test needs a fresh frozen period.
        groups: dict[str, list[Outcome]] = {}
        for o in outcomes:
            planned_end = o.signal_time + interval * assumptions.horizon_bars
            partition = ("train" if o.entry_time < cut1 and planned_end <= cut1 else
                         "validation" if cut1 <= o.entry_time < cut2 and planned_end <= cut2 else "purged")
            if partition == "purged":
                continue
            key = f"{partition}|{o.pattern}|{'buy' if o.direction == 1 else 'sell'}|{o.alignment}"
            groups.setdefault(key, []).append(o)
        result["timeframes"][tf] = {
            "bars": len(bars), "candidate_signals": candidate_count,
            "evaluated_signals": len(outcomes),
            "excluded_full_horizon_boundary": excluded_boundary,
            "cut1_utc": cut1.isoformat(), "cut2_utc": cut2.isoformat(),
            "sealed_holdout_signals": sealed,
            "groups": {key: summarize(value) for key, value in sorted(groups.items())},
        }
    result["validation_status"] = "NO VALIDATED EDGE"
    return result
