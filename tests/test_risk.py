"""Artificial account/cash fixtures test software only; no market evidence."""

from dataclasses import fields
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from ict_statistical_edge.risk import (
    PerLotRisk, RiskEngine, RiskLimits, RiskStateError, SafetyEvidence, VolumeSpec,
)


BASE = datetime(2026, 11, 23, 12, tzinfo=timezone.utc)  # Monday UTC.
VALID_EVIDENCE = SafetyEvidence(**{field.name: True for field in fields(SafetyEvidence)})


def per_lot(**overrides):
    values = dict(stop_loss_cash="100", commission_cash="4", slippage_cash="6",
                  margin_cash="1000", currency="USD", source="UNIT TEST FIXTURE", verified=True)
    values.update(overrides)
    return PerLotRisk(**values)


class RiskTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "account.json"
        self.engine = RiskEngine(self.path, "unit-test-account", "USD")
        self.engine.initialize_new_account(equity="10000", at=BASE)

    def assess(self, **overrides):
        values = dict(equity="10000", at=BASE, open_risk_cash="0", free_margin_cash="10000",
                      per_lot=per_lot(), volume_spec=VolumeSpec("0.01", "0.01", "100"),
                      evidence=VALID_EVIDENCE)
        values.update(overrides)
        return self.engine.assess(**values)

    def test_defaults_and_signal_only_even_when_research_gate_passes(self):
        limits = self.engine.limits
        self.assertEqual((limits.per_trade_fraction, limits.total_open_fraction,
                          limits.daily_loss_fraction, limits.weekly_loss_fraction,
                          limits.peak_drawdown_fraction, limits.consecutive_loss_trigger),
                         (Decimal(".005"), Decimal(".01"), Decimal(".02"),
                          Decimal(".04"), Decimal(".08"), 3))
        decision = self.assess()
        self.assertTrue(decision.research_approved)
        self.assertEqual(self.engine.mode, "SIGNAL ONLY")
        self.assertFalse(decision.execution_allowed)

    def test_default_and_each_missing_evidence_gate_reject(self):
        default = self.assess(evidence=None)
        self.assertFalse(default.research_approved)
        self.assertEqual(set(default.reasons), {field.name for field in fields(SafetyEvidence)})
        for field in fields(SafetyEvidence):
            flags = {candidate.name: candidate.name != field.name for candidate in fields(SafetyEvidence)}
            with self.subTest(gate=field.name):
                rejected = self.assess(evidence=SafetyEvidence(**flags))
                self.assertEqual(rejected.reasons, (field.name,))
                self.assertEqual(rejected.volume, 0)

    def test_costs_and_decimal_floor_never_round_risk_up(self):
        result = self.assess()
        self.assertEqual((result.cash_budget, result.volume, result.cash_risk),
                         (Decimal("50"), Decimal(".45"), Decimal("49.50")))
        # Exact boundary: a binary-float floor can lose or add one step here.
        result = self.assess(per_lot=per_lot(stop_loss_cash=".1", commission_cash="0", slippage_cash="0"),
                             volume_spec=VolumeSpec(".1", ".1", "500"), free_margin_cash="500000")
        self.assertEqual(result.volume, Decimal("500"))
        self.assertEqual(result.cash_risk, Decimal("50"))
        quarter = self.assess(volume_spec=VolumeSpec(".25", ".25", "100"))
        self.assertEqual(quarter.volume, Decimal(".25"))

    def test_portfolio_margin_and_maximum_caps(self):
        portfolio = self.assess(open_risk_cash="65")
        self.assertEqual(portfolio.cash_budget, Decimal("35"))
        self.assertEqual(portfolio.volume, Decimal(".31"))
        self.assertLessEqual(portfolio.cash_risk + Decimal("65"), Decimal("100"))
        margin = self.assess(free_margin_cash="100")
        self.assertEqual(margin.volume, Decimal(".10"))
        capped = self.assess(volume_spec=VolumeSpec(".01", ".01", ".205"))
        self.assertEqual(capped.volume, Decimal(".20"))
        self.assertIn("cash_risk_budget_exhausted", self.assess(open_risk_cash="100").reasons)

    def test_minimum_volume_does_not_override_risk_or_margin(self):
        for overrides in (dict(volume_spec=VolumeSpec(".5", ".1", "100")),
                          dict(free_margin_cash="9")):
            with self.subTest(overrides=overrides):
                rejected = self.assess(**overrides)
                self.assertFalse(rejected.research_approved)
                self.assertEqual(rejected.volume, 0)
                self.assertEqual(rejected.cash_risk, 0)

    def test_unverified_cash_calculation_and_currency_fail_closed(self):
        for calculation, reason in (
            (per_lot(verified=False), "per_lot_risk_unverified"),
            (per_lot(currency="EUR"), "risk_currency_mismatch"),
        ):
            with self.subTest(reason=reason):
                result = self.assess(per_lot=calculation)
                self.assertIn(reason, result.reasons)
                self.assertFalse(result.research_approved)

    def test_daily_exact_limit_is_latched_across_restart_and_next_day(self):
        state = self.engine.observe_account(equity="9800", at=BASE + timedelta(hours=1))
        self.assertIn("daily_loss_limit", state.halt_reasons)
        self.engine = RiskEngine(self.path, "unit-test-account", "USD")
        result = self.assess(equity="10000", at=BASE + timedelta(days=1))
        self.assertIn("daily_loss_limit", result.reasons)
        self.assertFalse(result.research_approved)
        self.assertIn("daily_loss_limit", self.engine.load().halt_reasons)

    def test_weekly_drawdown_and_nonpositive_equity_halt(self):
        for offset, equity in ((1, "9900"), (2, "9800"), (3, "9700"), (4, "9600")):
            state = self.engine.observe_account(equity=equity, at=BASE + timedelta(days=offset))
        self.assertIn("weekly_loss_limit", state.halt_reasons)
        state = self.engine.observe_account(equity="9200", at=BASE + timedelta(days=5))
        self.assertIn("equity_drawdown_limit", state.halt_reasons)
        state = self.engine.observe_account(equity="0", at=BASE + timedelta(days=7))
        self.assertIn("nonpositive_equity", state.halt_reasons)
        self.assertEqual(self.engine.load(), state)

    def test_peak_equity_and_projected_period_risk_caps(self):
        self.engine.observe_account(equity="10100", at=BASE + timedelta(minutes=1))
        state = self.engine.observe_account(equity="9820", at=BASE + timedelta(minutes=2))
        self.assertEqual(state.peak_equity, Decimal("10100"))
        self.assertEqual(state.day_equity, Decimal("10000"))
        result = self.assess(equity="9820", at=BASE + timedelta(minutes=2))
        self.assertEqual(result.cash_budget, Decimal("20"))
        self.assertEqual(result.volume, Decimal(".18"))

    def assert_open_risk_reserves_floor_room(self, *, equity, at):
        # These states each have 20 cash remaining at their controlling floor.
        zero = self.assess(equity=equity, at=at)
        self.assertTrue(zero.research_approved)
        self.assertEqual(zero.cash_budget, Decimal("20"))
        partial = self.assess(equity=equity, at=at, open_risk_cash="10")
        self.assertTrue(partial.research_approved)
        self.assertEqual(partial.cash_budget, Decimal("10"))
        self.assertEqual(partial.cash_risk, Decimal("9.90"))
        self.assertLessEqual(Decimal("10") + partial.cash_risk, Decimal("20"))
        for existing_risk in ("20", "30"):
            rejected = self.assess(equity=equity, at=at, open_risk_cash=existing_risk)
            self.assertFalse(rejected.research_approved)
            self.assertEqual(rejected.cash_budget, 0)
            self.assertEqual(rejected.cash_risk, 0)

    def test_existing_open_risk_reserves_daily_loss_headroom(self):
        self.assert_open_risk_reserves_floor_room(equity="9820", at=BASE + timedelta(minutes=1))

    def stage_daily_equities(self, observations):
        previous_equity = "10000"
        for day, equity in observations:
            timestamp = BASE + timedelta(days=day)
            # Reconcile the unchanged equity at each new period before applying
            # its intraday loss, so the intended floor is tested in isolation.
            self.engine.observe_account(equity=previous_equity, at=timestamp)
            self.engine.observe_account(equity=equity, at=timestamp + timedelta(minutes=1))
            previous_equity = equity

    def test_existing_open_risk_reserves_weekly_loss_headroom(self):
        self.stage_daily_equities(((1, "9900"), (2, "9800"), (3, "9700"), (4, "9620")))
        self.assert_open_risk_reserves_floor_room(equity="9620", at=BASE + timedelta(days=4, minutes=1))

    def test_existing_open_risk_reserves_peak_drawdown_headroom(self):
        # Staged losses cross UTC weeks without breaching the prior daily or
        # weekly limits; the persistent peak floor becomes the controlling one.
        self.stage_daily_equities(((1, "9900"), (2, "9800"), (3, "9700"), (4, "9620"),
                                   (7, "9620"), (8, "9500"), (9, "9380"), (14, "9380"),
                                   (15, "9220")))
        self.assert_open_risk_reserves_floor_room(equity="9220", at=BASE + timedelta(days=15, minutes=1))

    def test_utc_period_rollover_uses_boundary_conservative_equity(self):
        self.engine.observe_account(equity="9950", at=BASE + timedelta(hours=11))
        # Local UTC+7 Tuesday 07:01 is UTC Tuesday 00:01.
        timestamp = datetime(2026, 11, 24, 7, 1, tzinfo=timezone(timedelta(hours=7)))
        state = self.engine.observe_account(equity="9920", at=timestamp)
        self.assertEqual(state.day_utc, "2026-11-24")
        self.assertEqual(state.day_equity, Decimal("9950"))
        self.assertEqual(state.week_utc, "2026-11-23")
        self.assertEqual(state.week_equity, Decimal("10000"))
        self.assertEqual(state.observed_at.utcoffset(), timedelta(0))
        state = self.engine.observe_account(equity="9900", at=BASE + timedelta(days=7))
        self.assertEqual(state.week_utc, "2026-11-30")
        self.assertEqual(state.week_equity, Decimal("9920"))

    def test_crossing_utc_boundary_cannot_erase_previous_limit(self):
        state = self.engine.observe_account(equity="9799", at=BASE + timedelta(days=7))
        self.assertIn("daily_loss_limit", state.halt_reasons)
        self.assertEqual(self.engine.load().halt_reasons, state.halt_reasons)

    def test_loss_streak_persists_win_resets_before_halt_duplicate_rejected(self):
        for number in (1, 2):
            self.engine.observe_account(equity=str(10000 - number), at=BASE + timedelta(minutes=number),
                                        closed_trade_id=f"loss-{number}", closed_trade_pnl="-1")
        self.engine = RiskEngine(self.path, "unit-test-account", "USD")
        state = self.engine.observe_account(equity="9998", at=BASE + timedelta(minutes=3),
                                            closed_trade_id="flat", closed_trade_pnl="0")
        self.assertEqual(state.consecutive_losses, 2)
        state = self.engine.observe_account(equity="9999", at=BASE + timedelta(minutes=4),
                                            closed_trade_id="win", closed_trade_pnl="1")
        self.assertEqual(state.consecutive_losses, 0)
        for number in (3, 4, 5):
            state = self.engine.observe_account(equity=str(10000 - number), at=BASE + timedelta(minutes=number + 2),
                                                closed_trade_id=f"loss-{number}", closed_trade_pnl="-1")
        self.assertIn("consecutive_loss_limit", state.halt_reasons)
        before = self.path.read_bytes()
        with self.assertRaises(RiskStateError):
            self.engine.observe_account(equity="9995", at=BASE + timedelta(minutes=8),
                                        closed_trade_id="loss-5", closed_trade_pnl="-1")
        self.assertEqual(self.path.read_bytes(), before)
        self.assertIn("consecutive_loss_limit", RiskEngine(self.path, "unit-test-account", "USD").load().halt_reasons)

    def test_missing_corrupt_and_wrong_identity_state_never_bootstrap(self):
        original = self.path.read_bytes()
        for corrupt in (b"{", b"{}", b'{"schema_version":1,"schema_version":1}',
                        original.replace(b'"equity":"10000"', b'"equity":"10001"'),
                        original.replace(b'"equity":"10000"', b'"equity":NaN')):
            with self.subTest(corrupt=corrupt[:50]):
                self.path.write_bytes(corrupt)
                with self.assertRaises(RiskStateError):
                    self.engine.load()
                self.assertEqual(self.path.read_bytes(), corrupt)
        self.path.write_bytes(original)
        for engine in (RiskEngine(self.path, "different-account", "USD"),
                       RiskEngine(self.path, "unit-test-account", "EUR"),
                       RiskEngine(self.path, "unit-test-account", "USD", RiskLimits(per_trade_fraction=".004"))):
            with self.assertRaises(RiskStateError):
                engine.load()
        missing = RiskEngine(self.path.with_name("missing.json"), "missing", "USD")
        with self.assertRaises(RiskStateError):
            missing.load()
        self.assertFalse(missing.path.exists())
        with self.assertRaises(RiskStateError):
            self.engine.initialize_new_account(equity="10000", at=BASE)
        self.assertEqual(self.path.read_bytes(), original)

    def test_checksummed_but_inconsistent_state_is_rejected(self):
        envelope = json.loads(self.path.read_text())
        envelope["payload"]["equity"] = "9800"  # Omitted daily halt cannot be silently accepted.
        encoded = json.dumps(envelope["payload"], sort_keys=True, separators=(",", ":"), allow_nan=False)
        envelope["sha256"] = sha256(encoded.encode()).hexdigest()
        self.path.write_text(json.dumps(envelope))
        with self.assertRaises(RiskStateError):
            self.engine.load()

    def test_checksummed_revision_and_loss_counters_must_match_event_history(self):
        self.engine.observe_account(equity="9999", at=BASE + timedelta(minutes=1),
                                    closed_trade_id="loss", closed_trade_pnl="-1")
        original = self.path.read_text()
        for field, value in (("revision", 0), ("consecutive_losses", 2)):
            envelope = json.loads(original)
            envelope["payload"][field] = value
            encoded = json.dumps(envelope["payload"], sort_keys=True, separators=(",", ":"), allow_nan=False)
            envelope["sha256"] = sha256(encoded.encode()).hexdigest()
            self.path.write_text(json.dumps(envelope))
            with self.subTest(field=field), self.assertRaises(RiskStateError):
                self.engine.load()

    def test_atomic_write_failure_and_occupied_lock_preserve_checkpoint(self):
        before = self.path.read_bytes()
        with patch("ict_statistical_edge.risk.os.replace", side_effect=OSError("unit test write failure")):
            with self.assertRaises(RiskStateError):
                self.assess()
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(list(self.path.parent.glob("*.tmp")), [])
        lock = self.path.with_name(self.path.name + ".lock")
        lock.write_text("unit test crash marker")
        with self.assertRaises(RiskStateError):
            self.assess()
        self.assertEqual(self.path.read_bytes(), before)

    def test_invalid_values_times_and_configs_rejected_without_state_change(self):
        before = self.path.read_bytes()
        for value in (float("nan"), float("inf"), "-Infinity", True, "1e100", "1e-100", "bad"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.assess(equity=value)
                with self.assertRaises(ValueError):
                    per_lot(stop_loss_cash=value)
        for kwargs in (dict(open_risk_cash="-1"), dict(free_margin_cash="-1"),
                       dict(at=BASE.replace(tzinfo=None))):
            with self.assertRaises(ValueError):
                self.assess(**kwargs)
        with self.assertRaises(RiskStateError):
            self.assess(at=BASE - timedelta(seconds=1))
        for builder in (lambda: RiskLimits(per_trade_fraction="NaN"),
                        lambda: RiskLimits(per_trade_fraction=".02"),
                        lambda: RiskLimits(consecutive_loss_trigger=True),
                        lambda: VolumeSpec(".015", ".01", "1"),
                        lambda: VolumeSpec(".1", ".1", ".01"),
                        lambda: per_lot(commission_cash="-1"),
                        lambda: per_lot(source=""),
                        lambda: SafetyEvidence(data_valid=1)):
            with self.assertRaises(ValueError):
                builder()
        self.assertEqual(self.path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
