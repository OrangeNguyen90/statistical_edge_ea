"""Artificial candles/labels test scheduling; no market edge is implied."""

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ict_statistical_edge.conditional_dataset import ConditionalSample
from ict_statistical_edge.data import Bar
from ict_statistical_edge.opportunities import match_labeled_opportunities, schedule_opportunities
from ict_statistical_edge.opportunity_experiment import main, neural_progression_gate
from ict_statistical_edge.patterns import Signal

BASE = datetime(2025, 1, 1, tzinfo=timezone.utc)


def artificial_bars():
    return [Bar(BASE + timedelta(minutes=5 * i), 100, 102, 98, 101, 10, 2) for i in range(45)]


def choices(bars=None, cutoff=BASE + timedelta(hours=4)):
    simultaneous = [Signal("fair_value_gap", 1, 20), Signal("engulfing", 1, 20),
                    Signal("engulfing", -1, 20)]
    with patch("ict_statistical_edge.opportunities.signals_at", return_value=simultaneous):
        return schedule_opportunities(artificial_bars() if bars is None else bars, cutoff, horizon_bars=3)


def labeled(choice):
    return ConditionalSample(choice.signal_time, choice.signal_time,
        (datetime.fromisoformat(choice.signal_time) + timedelta(minutes=5)).isoformat(),
        choice.planned_end_time, choice.pattern, choice.direction,
        {"x": 1.0}, 1, -1.1, "stop", False, {"M5": choice.signal_time})


class OpportunityTests(unittest.TestCase):
    def test_fixed_arbitration_full_reservation_and_count_partition(self):
        schedule, diagnostics = choices()
        self.assertTrue(schedule)
        self.assertEqual((schedule[0].pattern, schedule[0].direction), ("engulfing", -1))
        for left, right in zip(schedule, schedule[1:]):
            self.assertEqual(left.planned_end_time, right.signal_time)
        self.assertEqual(diagnostics["detected_signals"], sum(diagnostics[key] for key in (
            "excluded_lookback_gap", "excluded_zero_atr", "blocked_overlap_signals",
            "simultaneous_signals_suppressed", "scheduled_decisions")))

    def test_missing_label_never_releases_reserved_time_or_substitutes_signal(self):
        schedule, _ = choices()
        selected, diagnostics = match_labeled_opportunities(schedule, [labeled(row) for row in schedule[1:]])
        self.assertEqual([row.signal_time for row in selected], [row.signal_time for row in schedule[1:]])
        self.assertEqual(diagnostics["excluded_unlabelable_or_context"], 1)
        changed = [replace(labeled(row), net_r=999, outcome=0, status="target") for row in schedule]
        self.assertEqual([row.signal_time for row in match_labeled_opportunities(schedule, changed)[0]],
                         [row.signal_time for row in schedule])

    def test_schedule_future_data_invariance_and_closed_boundary(self):
        cutoff = BASE + timedelta(minutes=150)
        prefix, _ = choices(cutoff=cutoff)
        class Sealed:
            time = cutoff  # This candle has not closed; accessing OHLC would fail.
        self.assertEqual(prefix, choices(artificial_bars()[:30] + [Sealed()], cutoff)[0])
        changed = artificial_bars()
        for index in range(30, len(changed)):
            changed[index] = replace(changed[index], high=float("nan"))
        self.assertEqual(prefix, choices(changed, cutoff)[0])

    def test_gap_after_decision_does_not_erase_its_reservation(self):
        bars = artificial_bars()
        bars[21:] = [replace(row, time=row.time + timedelta(minutes=5)) for row in bars[21:]]
        schedule, diagnostics = choices(bars)
        self.assertEqual(schedule[0], choices()[0][0])
        self.assertGreater(diagnostics["excluded_lookback_gap"], 0)

    def test_invalid_schedule_inputs_and_duplicate_matches(self):
        for horizon in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                schedule_opportunities(artificial_bars(), BASE, horizon_bars=horizon)
        with self.assertRaises(ValueError):
            schedule_opportunities(artificial_bars(), BASE.replace(tzinfo=None))
        for bars in ([artificial_bars()[0]] * 2,
                     [replace(artificial_bars()[0], low=float("nan"))]):
            with self.assertRaises(ValueError):
                schedule_opportunities(bars, BASE + timedelta(days=1))
        schedule, _ = choices()
        with self.assertRaises(ValueError):
            match_labeled_opportunities(schedule, [labeled(schedule[0])] * 2)
        with self.assertRaises(ValueError):
            match_labeled_opportunities([schedule[0]] * 2, [])
        with self.assertRaises(ValueError):
            match_labeled_opportunities(schedule, [replace(labeled(schedule[0]), planned_end_time=BASE.isoformat())])

    def test_output_collision_preserves_prior_report(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "prior.json"
            path.write_text("preserve", encoding="utf-8")
            with self.assertRaises(SystemExit):
                main(["--data-dir", directory, "--output", str(path)])
            self.assertEqual(path.read_text(encoding="utf-8"), "preserve")

    def test_neural_gate_requires_every_preregistered_condition(self):
        def score(loss, brier, selected=101, mean=0.1):
            return {"log_loss": loss, "multiclass_brier": brier,
                    "hypothetical_policy": {"selected_events": selected, "mean_realized_net_r_selected": mean}}
        evidence = {"pooled": {"class_frequency": score(0.7, 0.4),
                    "pattern_direction_frequency": score(0.6, 0.3),
                    "logistic_m5_calibrated": score(0.5, 0.2)}}
        self.assertTrue(neural_progression_gate(evidence)["passed"])
        for learned in (score(0.6, 0.2), score(0.5, 0.3), score(0.5, 0.2, 99),
                        score(0.5, 0.2, mean=-0.1), score(float("nan"), 0.2)):
            evidence["pooled"]["logistic_m5_calibrated"] = learned
            self.assertFalse(neural_progression_gate(evidence)["passed"])
        self.assertFalse(neural_progression_gate({})["passed"])


if __name__ == "__main__":
    unittest.main()
