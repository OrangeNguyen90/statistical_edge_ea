"""Artificial fixtures for screening eligibility and probability semantics."""

import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from ict_statistical_edge.data import Bar
from ict_statistical_edge.patterns import Signal
from ict_statistical_edge.research import Assumptions, Outcome, research, simulate, summarize


START = datetime(2024, 1, 2, tzinfo=timezone.utc)
ASSUMPTIONS = Assumptions(0.01, None, 0, 0, 1, 2, 3)


def bars(count=26, minutes=5):
    return [Bar(START + timedelta(minutes=i * minutes), 100, 101, 99, 100, 100, 0)
            for i in range(count)]


class ScreenIntegrityTests(unittest.TestCase):
    def test_full_horizon_gap_rejects_fast_target_and_stop_before_price_access(self):
        for high, low in ((105, 99), (101, 97)):
            with self.subTest(high=high, low=low):
                series = bars()
                series[21] = Bar(series[21].time, 100, high, low, 100, 100, 0)
                original = series[23]
                series[23] = Bar(original.time + timedelta(minutes=1), 100, 101, 99, 100, 100, 0)
                with patch("ict_statistical_edge.research._atr", side_effect=AssertionError("OHLC read")):
                    self.assertIsNone(simulate(series, "M5", Signal("probe", 1, 20), ASSUMPTIONS))

    def test_full_horizon_cutoff_rejects_fast_target_before_price_access(self):
        series = bars()
        series[21] = Bar(series[21].time, 100, 105, 99, 100, 100, 0)
        with patch("ict_statistical_edge.research._atr", side_effect=AssertionError("OHLC read")):
            self.assertIsNone(simulate(series, "M5", Signal("probe", 1, 20), ASSUMPTIONS,
                                       outcome_cutoff=series[22].time))

    def test_full_horizon_ending_exactly_at_cutoff_is_eligible(self):
        series = bars()
        series[21] = Bar(series[21].time, 100, 105, 99, 100, 100, 0)
        result = simulate(series, "M5", Signal("probe", 1, 20), ASSUMPTIONS,
                          outcome_cutoff=series[24].time)
        self.assertEqual(result.status, "target")
        self.assertEqual(result.exit_time, series[22].time)

    def test_research_purges_full_train_horizon_before_simulation(self):
        datasets = {tf: bars(101, minutes) for tf, minutes in
                    (("M5", 5), ("M15", 15), ("H1", 60), ("H4", 240), ("D1", 1440))}
        # Both probes could hit a target early; only index 56 has its complete
        # planned horizon ending by the 60%-calendar training cutoff.
        signals = [Signal("probe", 1, 56), Signal("probe", 1, 57)]
        for tf in ("M5", "M15"):
            series = datasets[tf]
            series[57] = Bar(series[57].time, 100, 105, 99, 100, 100, 0)
            series[58] = Bar(series[58].time, 100, 106, 99, 100, 100, 0)
        original_simulate = simulate
        with patch("ict_statistical_edge.research.detect", return_value=signals), \
             patch("ict_statistical_edge.research.simulate", wraps=original_simulate) as simulation:
            report = research(datasets, ASSUMPTIONS)
        self.assertEqual(simulation.call_count, 2)
        for tf in ("M5", "M15"):
            frame = report["timeframes"][tf]
            self.assertEqual(frame["evaluated_signals"], 1)
            self.assertEqual(sum(group["count"] for group in frame["groups"].values()), 1)
            self.assertTrue(all(name.startswith("train|") for name in frame["groups"]))

    def test_unconditional_outcomes_include_profitable_timeout_and_ambiguity(self):
        def outcome(status, net_r):
            return Outcome("probe", 1, START, START, START + timedelta(minutes=5), status, net_r, "mixed")

        result = summarize([outcome("target", 2), outcome("target_gap", 2),
                            outcome("stop", -1), outcome("ambiguous_stop", -1),
                            outcome("timeout", 0.25)])
        self.assertEqual(result["p_win"], 0.4)
        self.assertEqual(result["p_loss"], 0.4)
        self.assertEqual(result["p_timeout"], 0.2)
        self.assertAlmostEqual(sum(result[name] for name in ("p_win", "p_loss", "p_timeout")), 1)
        self.assertEqual(result["p_tp_before_sl_conditional_on_barrier"], 0.5)
        self.assertEqual(result["p_tp_before_sl"], 0.5)
        self.assertIn("conditional", result["probability_semantics"])
        self.assertEqual(result["ambiguous_stops"], 1)
        self.assertEqual(result["profitable_fraction_all"], 0.6)

    def test_only_timeouts_have_zero_win_and_loss_probability(self):
        event = Outcome("probe", 1, START, START, START + timedelta(minutes=5), "timeout", 0.1, "mixed")
        result = summarize([event])
        self.assertEqual((result["p_win"], result["p_loss"], result["p_timeout"]), (0, 0, 1))
        self.assertIsNone(result["p_tp_before_sl_conditional_on_barrier"])

    def test_empty_summary_has_no_estimated_probabilities(self):
        result = summarize([])
        self.assertTrue(all(result[name] is None for name in ("p_win", "p_loss", "p_timeout")))


if __name__ == "__main__":
    unittest.main()
