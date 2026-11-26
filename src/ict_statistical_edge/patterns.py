"""Deterministic candidate detectors; all decisions use closed current/past bars."""

from __future__ import annotations

from dataclasses import dataclass

from .data import Bar


@dataclass(frozen=True)
class Signal:
    pattern: str
    direction: int  # +1 buy, -1 sell
    index: int


PATTERNS = (
    "engulfing", "pin_rejection", "inside_breakout", "outside_reversal",
    "range_breakout", "false_breakout", "liquidity_sweep", "trend_pullback",
    "compression_breakout", "fair_value_gap",
)


def _atr(bars: list[Bar], i: int, n: int = 14) -> float:
    if i < n:
        return 0.0
    return sum(max(bars[j].high - bars[j].low,
                   abs(bars[j].high - bars[j - 1].close),
                   abs(bars[j].low - bars[j - 1].close)) for j in range(i - n + 1, i + 1)) / n


def signals_at(bars: list[Bar], i: int) -> list[Signal]:
    if i < 20 or i >= len(bars):
        return []
    a, b, c = bars[i - 2], bars[i - 1], bars[i]
    out: list[Signal] = []

    def emit(name: str, direction: int) -> None:
        out.append(Signal(name, direction, i))

    body = abs(c.close - c.open)
    span = c.high - c.low
    atr = _atr(bars, i)
    prev20_high = max(x.high for x in bars[i - 20:i])
    prev20_low = min(x.low for x in bars[i - 20:i])

    # Opposite bodies; current real body strictly covers the previous one.
    if b.close < b.open and c.close > c.open and c.open <= b.close and c.close >= b.open:
        emit("engulfing", 1)
    if b.close > b.open and c.close < c.open and c.open >= b.close and c.close <= b.open:
        emit("engulfing", -1)
    # Rejection wick at least twice the body and at least half the full range.
    if span > 0 and body <= 0.35 * span:
        lower = min(c.open, c.close) - c.low
        upper = c.high - max(c.open, c.close)
        if lower >= max(2 * body, 0.5 * span) and c.close > c.low + 0.5 * span:
            emit("pin_rejection", 1)
        if upper >= max(2 * body, 0.5 * span) and c.close < c.low + 0.5 * span:
            emit("pin_rejection", -1)
    # Bar b is inside mother a; c closes outside the mother.
    if b.high < a.high and b.low > a.low:
        if c.close > a.high:
            emit("inside_breakout", 1)
        if c.close < a.low:
            emit("inside_breakout", -1)
    # Outside bar closes in the opposite third of the prior candle's direction.
    if c.high > b.high and c.low < b.low and span > 0:
        if b.close < b.open and c.close >= c.low + (2 / 3) * span:
            emit("outside_reversal", 1)
        if b.close > b.open and c.close <= c.low + span / 3:
            emit("outside_reversal", -1)
    # First close beyond a rolling 20-bar extreme; prior close was within it.
    if c.close > prev20_high and b.close <= prev20_high:
        emit("range_breakout", 1)
    if c.close < prev20_low and b.close >= prev20_low:
        emit("range_breakout", -1)
    # A failed 20-bar breakout, with close back inside the observed range.
    if c.high > prev20_high and c.close < prev20_high and c.close < c.open:
        emit("false_breakout", -1)
    if c.low < prev20_low and c.close > prev20_low and c.close > c.open:
        emit("false_breakout", 1)
    # Five-bar raid, rejection and at least 0.5 ATR displacement body.
    high5 = max(x.high for x in bars[i - 5:i])
    low5 = min(x.low for x in bars[i - 5:i])
    if atr > 0 and body >= 0.5 * atr:
        if c.low < low5 and c.close > low5 and c.close > c.open:
            emit("liquidity_sweep", 1)
        if c.high > high5 and c.close < high5 and c.close < c.open:
            emit("liquidity_sweep", -1)
    # Ten-bar average above/below twenty-bar average, one-bar pullback, resumption.
    avg10 = sum(x.close for x in bars[i - 10:i]) / 10
    avg20 = sum(x.close for x in bars[i - 20:i]) / 20
    if avg10 > avg20 and b.close < b.open and c.close > b.high:
        emit("trend_pullback", 1)
    if avg10 < avg20 and b.close > b.open and c.close < b.low:
        emit("trend_pullback", -1)
    # Prior five bars compressed relative to earlier fifteen; c breaks that box.
    recent = bars[i - 5:i]
    earlier = bars[i - 20:i - 5]
    mean_recent = sum(x.high - x.low for x in recent) / 5
    mean_earlier = sum(x.high - x.low for x in earlier) / 15
    if mean_earlier > 0 and mean_recent <= 0.65 * mean_earlier:
        if c.close > max(x.high for x in recent):
            emit("compression_breakout", 1)
        if c.close < min(x.low for x in recent):
            emit("compression_breakout", -1)
    # Three-candle imbalance visible only after c has closed.
    if atr > 0 and body >= 0.8 * atr:
        if c.low > a.high and c.close > c.open:
            emit("fair_value_gap", 1)
        if c.high < a.low and c.close < c.open:
            emit("fair_value_gap", -1)
    return out


def detect(bars: list[Bar]) -> list[Signal]:
    return [signal for i in range(20, len(bars)) for signal in signals_at(bars, i)]
