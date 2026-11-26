import csv
import tempfile
import unittest
from unittest.mock import patch
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ict_statistical_edge.data import Bar, closed_prefix, load_csv
from ict_statistical_edge.patterns import Signal, signals_at
from ict_statistical_edge.research import Assumptions, HTFBias, research, simulate
from ict_statistical_edge.quality_profile import reconcile
from ict_statistical_edge.scenario_report import summarize_reports


START = datetime(2024, 1, 2, tzinfo=timezone.utc)


def bars(count: int, minutes: int = 5) -> list[Bar]:
    return [Bar(START + timedelta(minutes=i * minutes), 100, 101, 99, 100, 100, 0)
            for i in range(count)]


class DataTests(unittest.TestCase):
    def test_cross_timeframe_reconciliation_detects_mismatch(self):
        child = [Bar(START + timedelta(minutes=5 * i), 100, 101, 99, 100, 10, 5)
                 for i in range(3)]
        parent = [Bar(START, 100, 102, 99, 100, 30, 5)]
        result = reconcile(child, parent, "M5", "M15", 0.01)
        self.assertEqual(result["complete_child_groups"], 1)
        self.assertEqual(result["price_mismatches"], 1)
        self.assertEqual(result["tick_volume_mismatches"], 0)

    def test_duplicate_rejected_and_gaps_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bars.csv"
            with path.open("w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(("timestamp", "open", "high", "low", "close", "tick_volume"))
                writer.writerow(("2024-01-02T00:00:00+00:00", 100, 101, 99, 100, 10))
                writer.writerow(("2024-01-02T00:10:00+00:00", 100, 101, 99, 100, 10))
            _, quality = load_csv(path, "M5")
            self.assertEqual(quality.gaps, 1)
            self.assertEqual(quality.missing_spread, 2)
            with path.open("a", encoding="utf-8") as f:
                f.write("2024-01-02T00:10:00+00:00,100,101,99,100,10\n")
            with self.assertRaisesRegex(ValueError, "duplicate or out of order"):
                load_csv(path, "M5")

    def test_unclosed_higher_bar_hidden(self):
        hourly = bars(21, 60)
        asof = hourly[-1].time + timedelta(minutes=30)
        self.assertEqual(len(closed_prefix(hourly, "H1", asof)), 20)
        self.assertEqual(HTFBias(hourly, "H1").at(asof), 0)

    def test_higher_bias_changes_only_after_bar_close(self):
        hourly = [Bar(START + timedelta(hours=i), 100 + i, 100 + i, 100 + i,
                      100 + i, 100, 0) for i in range(20)]
        hourly.append(Bar(START + timedelta(hours=20), 1, 1, 1, 1, 100, 0))
        bias = HTFBias(hourly, "H1")
        self.assertEqual(bias.at(hourly[-1].time + timedelta(minutes=30)), 1)
        self.assertEqual(bias.at(hourly[-1].time + timedelta(hours=1)), -1)

    def test_naive_time_needs_explicit_zone(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bars.csv"
            path.write_text("timestamp,open,high,low,close,tick_volume\n"
                            "2024-01-02T00:00:00,100,101,99,100,10\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "broker-timezone"):
                load_csv(path, "M5")
            parsed, _ = load_csv(path, "M5", "UTC")
            self.assertEqual(parsed[0].time, START)

    def test_ambiguous_dst_time_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bars.csv"
            path.write_text("timestamp,open,high,low,close,tick_volume\n"
                            "2024-11-03T01:30:00,100,101,99,100,10\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "ambiguous or nonexistent"):
                load_csv(path, "M5", "America/New_York")


class ResearchTests(unittest.TestCase):
    def test_scenario_comparison_rejects_different_data_hashes(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            frame = {"bars": 100, "candidate_signals": 0, "evaluated_signals": 0,
                     "sealed_holdout_signals": 0, "cut1_utc": "2024-01-02T00:00:00+00:00",
                     "cut2_utc": "2024-01-03T00:00:00+00:00", "groups": {}}
            assumptions = {"reward_risk": 2, "slippage_points_each_side": 0,
                           "commission_r_round_turn": 0, "stop_atr": 1, "horizon_bars": 24}
            for index in (1, 2):
                path = Path(tmp) / f"screen{index}.json"
                path.write_text(json.dumps({"sources": {"M5": {"sha256": str(index)}},
                                            "research": {"assumptions": assumptions,
                                                         "timeframes": {"M5": frame, "M15": frame}}}),
                                encoding="utf-8")
                paths.append(path)
            with self.assertRaisesRegex(ValueError, "source hashes differ"):
                summarize_reports(paths)

    def test_both_barriers_count_as_stop(self):
        series = bars(23)
        series[21] = Bar(series[21].time, 100, 103, 97, 100, 100, 0)
        assumption = Assumptions(0.01, None, 0, 0, 1, 1, 1)
        result = simulate(series, "M5", Signal("probe", 1, 20), assumption)
        self.assertIsNotNone(result)
        self.assertEqual(result.status, "ambiguous_stop")
        self.assertEqual(result.net_r, -1)

    def test_gap_path_is_excluded(self):
        series = bars(23)
        series[21] = Bar(series[21].time + timedelta(minutes=5), 100, 101, 99, 100, 100, 0)
        assumption = Assumptions(0.01, None, 0, 0, 1, 2, 1)
        self.assertIsNone(simulate(series, "M5", Signal("probe", 1, 20), assumption))

    def test_bid_ask_spread_is_paid_on_timeout(self):
        series = bars(23)
        series[21] = Bar(series[21].time, 100, 101, 99, 100, 100, 10)
        assumption = Assumptions(0.01, None, 0, 0, 1, 2, 1)
        buy = simulate(series, "M5", Signal("probe", 1, 20), assumption)
        sell = simulate(series, "M5", Signal("probe", -1, 20), assumption)
        self.assertEqual(buy.status, "timeout")
        self.assertEqual(sell.status, "timeout")
        self.assertAlmostEqual(buy.net_r, -0.05)
        self.assertAlmostEqual(sell.net_r, -0.05)

    def test_signal_uses_no_future_bars(self):
        series = bars(24)
        series[20] = Bar(series[20].time, 100, 104, 99, 103, 100, 0)
        before = signals_at(series, 20)
        series[21] = Bar(series[21].time, 200, 201, 199, 200, 100, 0)
        self.assertEqual(before, signals_at(series, 20))
        self.assertIn(Signal("range_breakout", 1, 20), before)

    def test_holdout_outcome_is_not_evaluated(self):
        datasets = {tf: bars(100, minutes) for tf, minutes in
                    (("M5", 5), ("M15", 15), ("H1", 60), ("H4", 240), ("D1", 1440))}
        assumption = Assumptions(0.01, None, 0, 0, 1, 2, 1)
        with patch("ict_statistical_edge.research.detect", return_value=[Signal("probe", 1, 90)]), \
             patch("ict_statistical_edge.research.simulate", side_effect=AssertionError("holdout read")):
            report = research(datasets, assumption)
        self.assertEqual(report["timeframes"]["M5"]["sealed_holdout_signals"], 1)
        self.assertEqual(report["timeframes"]["M15"]["sealed_holdout_signals"], 1)
        self.assertEqual(report["timeframes"]["M5"]["groups"], {})

    def test_simulation_stops_before_reading_holdout_prices(self):
        class SealedBar:
            def __init__(self, time):
                self.time = time

            def __getattr__(self, name):
                raise AssertionError(f"holdout field accessed: {name}")

        series = bars(25)
        series[22] = SealedBar(series[22].time)
        assumption = Assumptions(0.01, None, 0, 0, 1, 2, 3)
        signal = Signal("probe", 1, 20)
        cutoff = series[22].time
        self.assertIsNone(simulate(series, "M5", signal, assumption, outcome_cutoff=cutoff))

        # A trade decided in a bar closing exactly at the cutoff remains valid.
        series[21] = Bar(series[21].time, 100, 101, 97, 100, 100, 0)
        result = simulate(series, "M5", signal, assumption, outcome_cutoff=cutoff)
        self.assertIsNotNone(result)
        self.assertEqual(result.status, "stop")
        self.assertEqual(result.exit_time, cutoff)

    def test_research_passes_holdout_cutoff_to_simulation(self):
        datasets = {tf: bars(100, minutes) for tf, minutes in
                    (("M5", 5), ("M15", 15), ("H1", 60), ("H4", 240), ("D1", 1440))}
        for tf in ("M5", "M15"):
            original = datasets[tf][79]
            datasets[tf][79] = Bar(original.time, original.open, original.high, original.low,
                                   original.close, original.tick_volume, None)
        assumption = Assumptions(0.01, None, 0, 0, 1, 2, 1)
        with patch("ict_statistical_edge.research.detect", return_value=[Signal("probe", 1, 78)]):
            report = research(datasets, assumption)
        self.assertEqual(report["timeframes"]["M5"]["evaluated_signals"], 0)
        self.assertEqual(report["timeframes"]["M15"]["evaluated_signals"], 0)

    def test_signal_lookback_crossing_gap_is_excluded(self):
        datasets = {tf: bars(100, minutes) for tf, minutes in
                    (("M5", 5), ("M15", 15), ("H1", 60), ("H4", 240), ("D1", 1440))}
        m5 = datasets["M5"]
        m5[20] = Bar(m5[20].time + timedelta(minutes=1), 100, 101, 99, 100, 100, 0)
        assumption = Assumptions(0.01, None, 0, 0, 1, 2, 1)
        with patch("ict_statistical_edge.research.detect", side_effect=[[Signal("probe", 1, 25)], []]), \
             patch("ict_statistical_edge.research.simulate", side_effect=AssertionError("gap read")):
            report = research(datasets, assumption)
        self.assertEqual(report["timeframes"]["M5"]["candidate_signals"], 0)


if __name__ == "__main__":
    unittest.main()
