"""Independent account protection and sizing for research; no order execution.

Inputs are reconciled account equity and conservative, account-currency cash
loss/margin per lot, supplied by a verified broker calculation later. No tick
value, exchange rate, fill, stop guarantee, or broker parity is inferred here.
The caller must include pending orders in open risk and reconcile every closed
trade exactly once. Cash deposits/withdrawals require separate reconciliation.

New accounts require explicit initialization. Missing/corrupt state and changed
limits fail closed. Monetary/streak halts have no automatic reset API, including
at UTC period rollover. A leftover lock after a crash requires manual review.
This is a local single-account checkpoint, not a broker event ledger or a
tamper-resistant audit store. Execution remains disabled even when a research
assessment passes.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict, dataclass, fields
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, localcontext
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import tempfile
from typing import Iterator


ZERO = Decimal("0")
HALTS = frozenset({"nonpositive_equity", "daily_loss_limit", "weekly_loss_limit",
                   "equity_drawdown_limit", "consecutive_loss_limit"})


class RiskStateError(ValueError):
    """An account cannot be assessed safely using this checkpoint."""


def _decimal(value: object, name: str, *, positive: bool = False,
             nonnegative: bool = False) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int, float, str)):
        raise ValueError(f"{name} must be a finite decimal number")
    try:
        result = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError(f"{name} must be a finite decimal number") from exc
    # Bound representation before exact Fraction arithmetic or persistence.
    if (not result.is_finite() or len(result.as_tuple().digits) > 30
            or (result and not -18 <= result.adjusted() <= 18)):
        raise ValueError(f"{name} must be finite and within supported precision/range")
    if positive and result <= 0 or nonnegative and result < 0:
        raise ValueError(f"{name} has an invalid sign")
    return result


def _utc(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("account timestamps must be timezone-aware")
    return value.astimezone(timezone.utc)


def _week(value: datetime) -> str:
    return (value.date() - timedelta(days=value.weekday())).isoformat()


def _canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


@dataclass(frozen=True)
class RiskLimits:
    per_trade_fraction: Decimal = Decimal("0.005")
    total_open_fraction: Decimal = Decimal("0.01")
    daily_loss_fraction: Decimal = Decimal("0.02")
    weekly_loss_fraction: Decimal = Decimal("0.04")
    peak_drawdown_fraction: Decimal = Decimal("0.08")
    consecutive_loss_trigger: int = 3

    def __post_init__(self) -> None:
        names = [f.name for f in fields(self) if f.name != "consecutive_loss_trigger"]
        for name in names:
            object.__setattr__(self, name, _decimal(getattr(self, name), name, positive=True))
        rates = [getattr(self, name) for name in names]
        if rates != sorted(rates) or any(rate >= 1 for rate in rates):
            raise ValueError("risk fractions must be ordered per-trade <= total <= daily <= weekly <= drawdown < 1")
        if (type(self.consecutive_loss_trigger) is not int
                or self.consecutive_loss_trigger < 1):
            raise ValueError("consecutive_loss_trigger must be a positive integer")

    @property
    def fingerprint(self) -> str:
        return sha256(_canonical({key: str(value) for key, value in asdict(self).items()}).encode()).hexdigest()


@dataclass(frozen=True)
class SafetyEvidence:
    """Caller attestations, not empirical evidence produced by this module."""

    costs_verified: bool = False
    data_valid: bool = False
    calibration_valid: bool = False
    model_valid: bool = False
    drift_ok: bool = False
    stop_verified: bool = False
    connection_ok: bool = False
    spread_ok: bool = False
    volatility_ok: bool = False
    execution_ok: bool = False
    positive_ev_validated: bool = False

    def __post_init__(self) -> None:
        if any(type(getattr(self, field.name)) is not bool for field in fields(self)):
            raise ValueError("safety evidence fields must be explicit booleans")


@dataclass(frozen=True)
class VolumeSpec:
    minimum: Decimal
    step: Decimal
    maximum: Decimal

    def __post_init__(self) -> None:
        for name in ("minimum", "step", "maximum"):
            object.__setattr__(self, name, _decimal(getattr(self, name), name, positive=True))
        if self.maximum < self.minimum or (Fraction(self.minimum) / Fraction(self.step)).denominator != 1:
            raise ValueError("volume minimum must be step-aligned and no larger than maximum")


@dataclass(frozen=True)
class PerLotRisk:
    """Verified conservative cash amounts in the account currency.

    stop_loss_cash excludes the separately supplied round-turn commission and
    adverse slippage allowances. Margin must be conservative for the proposed
    size; actual OrderCalcProfit/OrderCalcMargin parity remains an external gate.
    """

    stop_loss_cash: Decimal
    commission_cash: Decimal
    slippage_cash: Decimal
    margin_cash: Decimal
    currency: str
    source: str = ""
    verified: bool = False

    def __post_init__(self) -> None:
        for name in ("stop_loss_cash", "margin_cash"):
            object.__setattr__(self, name, _decimal(getattr(self, name), name, positive=True))
        for name in ("commission_cash", "slippage_cash"):
            object.__setattr__(self, name, _decimal(getattr(self, name), name, nonnegative=True))
        if (not isinstance(self.currency, str) or not re.fullmatch(r"[A-Z]{3}", self.currency)
                or not isinstance(self.source, str) or type(self.verified) is not bool):
            raise ValueError("invalid risk currency, source, or verification flag")
        if self.verified and not self.source.strip():
            raise ValueError("verified per-lot risk requires a calculation source")

    @property
    def total_cash(self) -> Decimal:
        with localcontext() as ctx:
            ctx.prec = 80
            return self.stop_loss_cash + self.commission_cash + self.slippage_cash


@dataclass(frozen=True)
class RiskState:
    account_id: str
    currency: str
    limits_hash: str
    created_at: datetime
    observed_at: datetime
    equity: Decimal
    peak_equity: Decimal
    day_equity: Decimal
    week_equity: Decimal
    day_utc: str
    week_utc: str
    consecutive_losses: int
    closed_trade_ids: tuple[str, ...]
    halt_reasons: tuple[str, ...]
    revision: int


@dataclass(frozen=True)
class RiskDecision:
    research_approved: bool
    volume: Decimal
    cash_risk: Decimal
    cash_budget: Decimal
    reasons: tuple[str, ...]

    @property
    def execution_allowed(self) -> bool:
        """This module cannot authorize DEMO or LIVE AUTO TRADING."""
        return False


def _halt_reasons(state: RiskState, limits: RiskLimits) -> tuple[str, ...]:
    reasons = set(state.halt_reasons)
    if state.equity <= 0:
        reasons.add("nonpositive_equity")
    for anchor, fraction, reason in (
        (state.day_equity, limits.daily_loss_fraction, "daily_loss_limit"),
        (state.week_equity, limits.weekly_loss_fraction, "weekly_loss_limit"),
        (state.peak_equity, limits.peak_drawdown_fraction, "equity_drawdown_limit"),
    ):
        if Fraction(state.equity) <= Fraction(anchor) * (1 - Fraction(fraction)):
            reasons.add(reason)
    if state.consecutive_losses >= limits.consecutive_loss_trigger:
        reasons.add("consecutive_loss_limit")
    return tuple(sorted(reasons))


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise RiskStateError("duplicate field in risk state")
        result[key] = value
    return result


class RiskEngine:
    """An immutable-limit, SIGNAL ONLY research account gate.

    At a UTC day/week transition, first test the prior anchors for a breach.
    Then use max(previous observed equity, current equity) as the new anchor,
    conservatively attributing an unobserved boundary loss to the new period.
    Loss streaks and all triggered halts survive period changes and restarts.
    """

    mode = "SIGNAL ONLY"

    def __init__(self, path: str | Path, account_id: str, currency: str,
                 limits: RiskLimits | None = None) -> None:
        if not isinstance(account_id, str) or not account_id.strip() or len(account_id) > 256:
            raise ValueError("account_id must be nonempty and at most 256 characters")
        if not isinstance(currency, str) or not re.fullmatch(r"[A-Z]{3}", currency):
            raise ValueError("currency must be a three-letter account currency")
        self.path = Path(path)
        self.account_id, self.currency = account_id, currency
        self.limits = limits if limits is not None else RiskLimits()
        if not isinstance(self.limits, RiskLimits):
            raise ValueError("limits must be validated RiskLimits")

    @contextmanager
    def _lock(self) -> Iterator[None]:
        lock = self.path.with_name(self.path.name + ".lock")
        try:
            handle = lock.open("x", encoding="utf-8")
        except OSError as exc:
            raise RiskStateError("risk state lock unavailable; account review required") from exc
        try:
            handle.close()
            yield
        finally:
            lock.unlink()

    def initialize_new_account(self, *, equity: object, at: datetime) -> RiskState:
        """Explicit bootstrap after reconciliation; never replaces any file."""
        value, timestamp = _decimal(equity, "equity", positive=True), _utc(at)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock():
            if self.path.exists():
                raise RiskStateError("risk state already exists; initialization refused")
            state = RiskState(self.account_id, self.currency, self.limits.fingerprint,
                              timestamp, timestamp, value, value, value, value,
                              timestamp.date().isoformat(), _week(timestamp), 0, (), (), 0)
            self._save(state)
        return state

    def _save(self, state: RiskState) -> None:
        payload = asdict(state)
        payload["created_at"], payload["observed_at"] = state.created_at.isoformat(), state.observed_at.isoformat()
        for name in ("equity", "peak_equity", "day_equity", "week_equity"):
            payload[name] = str(payload[name])
        envelope = {"schema_version": 1, "payload": payload,
                    "sha256": sha256(_canonical(payload).encode()).hexdigest()}
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent,
                                             prefix=self.path.name + ".", suffix=".tmp", delete=False) as handle:
                temporary = Path(handle.name)
                handle.write(_canonical(envelope) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
        except OSError as exc:
            raise RiskStateError("could not persist risk state; assessment refused") from exc
        finally:
            if temporary is not None and temporary.exists():
                temporary.unlink()

    def load(self) -> RiskState:
        """Strictly read the current atomic checkpoint; no bootstrap fallback."""
        try:
            envelope = json.loads(self.path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object)
            if (not isinstance(envelope, dict) or set(envelope) != {"schema_version", "payload", "sha256"}
                    or type(envelope["schema_version"]) is not int or envelope["schema_version"] != 1):
                raise RiskStateError("unsupported risk state schema")
            payload = envelope["payload"]
            if (not isinstance(payload, dict) or set(payload) != {f.name for f in fields(RiskState)}
                    or envelope["sha256"] != sha256(_canonical(payload).encode()).hexdigest()):
                raise RiskStateError("risk state fields or checksum invalid")
            if (payload["account_id"] != self.account_id or payload["currency"] != self.currency
                    or payload["limits_hash"] != self.limits.fingerprint):
                raise RiskStateError("risk state account, currency, or limits do not match")
            parsed = dict(payload)
            for name in ("created_at", "observed_at"):
                parsed[name] = _utc(datetime.fromisoformat(parsed[name]))
            for name in ("equity", "peak_equity", "day_equity", "week_equity"):
                if not isinstance(parsed[name], str):
                    raise RiskStateError("persisted cash amounts must be decimal strings")
                parsed[name] = _decimal(parsed[name], name, positive=name != "equity")
            for name in ("revision", "consecutive_losses"):
                if type(parsed[name]) is not int or parsed[name] < 0:
                    raise RiskStateError("invalid account counter")
            for name in ("closed_trade_ids", "halt_reasons"):
                values = parsed[name]
                if (not isinstance(values, list) or any(not isinstance(x, str) or not x.strip() for x in values)
                        or len(values) != len(set(values))):
                    raise RiskStateError("invalid account event or halt list")
                parsed[name] = tuple(values)
            state = RiskState(**parsed)
            if (state.observed_at < state.created_at or state.peak_equity < state.equity
                    or state.peak_equity < max(state.day_equity, state.week_equity)
                    or state.revision < len(state.closed_trade_ids)
                    or state.consecutive_losses > len(state.closed_trade_ids)
                    or state.day_utc != state.observed_at.date().isoformat()
                    or state.week_utc != _week(state.observed_at)
                    or not set(state.halt_reasons) <= HALTS
                    or state.halt_reasons != _halt_reasons(state, self.limits)):
                raise RiskStateError("inconsistent account protection state")
            return state
        except (OSError, ValueError, TypeError, KeyError, OverflowError) as exc:
            if isinstance(exc, RiskStateError):
                raise
            raise RiskStateError("missing or corrupt risk state; account review required") from exc

    def observe_account(self, *, equity: object, at: datetime,
                        closed_trade_id: str | None = None,
                        closed_trade_pnl: object | None = None) -> RiskState:
        value, timestamp = _decimal(equity, "equity"), _utc(at)
        if (closed_trade_id is None) != (closed_trade_pnl is None):
            raise ValueError("closed trade ID and net account-currency PnL must be supplied together")
        pnl = None
        if closed_trade_id is not None:
            if not isinstance(closed_trade_id, str) or not closed_trade_id.strip() or len(closed_trade_id) > 256:
                raise ValueError("closed trade ID must be nonempty and at most 256 characters")
            pnl = _decimal(closed_trade_pnl, "closed_trade_pnl")
        with self._lock():
            previous = self.load()
            if timestamp < previous.observed_at:
                raise RiskStateError("account observation time moved backwards")
            if closed_trade_id in previous.closed_trade_ids:
                raise RiskStateError("closed trade already recorded; reconcile duplicate event")
            streak = previous.consecutive_losses
            if pnl is not None:
                streak = streak + 1 if pnl < 0 else (0 if pnl > 0 else streak)
            # Evaluate loss against old anchors before rolling periods forward.
            updated = asdict(previous)
            updated.update(observed_at=timestamp, equity=value, peak_equity=max(previous.peak_equity, value),
                           consecutive_losses=streak, revision=previous.revision + 1)
            if closed_trade_id is not None:
                updated["closed_trade_ids"] = previous.closed_trade_ids + (closed_trade_id,)
            provisional = RiskState(**updated)
            updated["halt_reasons"] = _halt_reasons(provisional, self.limits)
            if timestamp.date().isoformat() != previous.day_utc:
                updated.update(day_utc=timestamp.date().isoformat(), day_equity=max(previous.equity, value))
            if _week(timestamp) != previous.week_utc:
                updated.update(week_utc=_week(timestamp), week_equity=max(previous.equity, value))
            # Nonpositive equity halts persist even if a new anchor would be invalid.
            if updated["day_equity"] <= 0:
                updated["day_equity"] = previous.day_equity
            if updated["week_equity"] <= 0:
                updated["week_equity"] = previous.week_equity
            state = RiskState(**updated)
            updated["halt_reasons"] = _halt_reasons(state, self.limits)
            state = RiskState(**updated)
            self._save(state)
            return state

    def assess(self, *, equity: object, at: datetime, open_risk_cash: object,
               free_margin_cash: object, per_lot: PerLotRisk,
               volume_spec: VolumeSpec, evidence: SafetyEvidence | None = None) -> RiskDecision:
        """Checkpoint equity, then floor an independent research-only size.

        Existing stop/pending exposure is summed without netting credit. The
        remaining daily/weekly/peak budgets reserve that existing exposure
        before allocating any new planned loss. Gaps can exceed all such
        budgets in practice. This assessment does not reserve an order size;
        the caller must reconcile exposure before assessing another candidate.
        """
        open_risk = _decimal(open_risk_cash, "open_risk_cash", nonnegative=True)
        free_margin = _decimal(free_margin_cash, "free_margin_cash", nonnegative=True)
        if not isinstance(per_lot, PerLotRisk) or not isinstance(volume_spec, VolumeSpec):
            raise ValueError("verified per-lot calculation and validated volume specification required")
        if evidence is None:
            evidence = SafetyEvidence()
        if not isinstance(evidence, SafetyEvidence):
            raise ValueError("validated safety evidence required")
        state = self.observe_account(equity=equity, at=at)
        reasons = list(state.halt_reasons)
        reasons.extend(field.name for field in fields(evidence) if not getattr(evidence, field.name))
        if not per_lot.verified:
            reasons.append("per_lot_risk_unverified")
        if per_lot.currency != state.currency:
            reasons.append("risk_currency_mismatch")
        with localcontext() as ctx:
            ctx.prec = 80
            budget = max(ZERO, min(
                state.equity * self.limits.per_trade_fraction,
                state.equity * self.limits.total_open_fraction - open_risk,
                state.equity - state.day_equity * (1 - self.limits.daily_loss_fraction) - open_risk,
                state.equity - state.week_equity * (1 - self.limits.weekly_loss_fraction) - open_risk,
                state.equity - state.peak_equity * (1 - self.limits.peak_drawdown_fraction) - open_risk,
            ))
            if budget <= 0:
                reasons.append("cash_risk_budget_exhausted")
            if reasons:
                return RiskDecision(False, ZERO, ZERO, budget, tuple(reasons))
            # Fraction performs exact integer floor, including non-power-of-ten
            # broker steps; there is no float rounding or minimum-volume bump.
            units = min(
                Fraction(budget) // (Fraction(per_lot.total_cash) * Fraction(volume_spec.step)),
                Fraction(free_margin) // (Fraction(per_lot.margin_cash) * Fraction(volume_spec.step)),
                Fraction(volume_spec.maximum) // Fraction(volume_spec.step),
            )
            volume = Decimal(units) * volume_spec.step
            if volume < volume_spec.minimum:
                return RiskDecision(False, ZERO, ZERO, budget, ("minimum_volume_exceeds_budget_or_margin",))
            return RiskDecision(True, volume, volume * per_lot.total_cash, budget, ())
