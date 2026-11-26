import json
import unittest
from dataclasses import asdict
from datetime import datetime, timedelta, timezone

from ict_statistical_edge.data import Bar
from ict_statistical_edge.ml_dataset import build_train_dataset, build_train_dataset_with_diagnostics
from ict_statistical_edge.patterns import Signal
from ict_statistical_edge.research import Assumptions, simulate


START = datetime(2024, 1, 2, tzinfo=timezone.utc)
ASSUMPTIONS = Assumptions(0.01, None, 0, 0, 1, 1, 1)


def sample_bars():
    bars = [Bar(START + timedelta(minutes=5 * i), 100, 101, 99, 100, 100, 0)
            for i in range(24)]
    bars[20] = Bar(bars[20].time, 100, 104, 99, 103, 200, 0)
    bars[21] = Bar(bars[21].time, 103, 110, 102, 108, 100, 0)
    return bars


class DatasetTests(unittest.TestCase):
    def test_known_signal_label_at_cutoff_and_serializable(self):
        series = sample_bars()
        cutoff = series[22].time
        samples = build_train_dataset(series, "M5", ASSUMPTIONS, cutoff)
        breakout = next(s for s in samples if s.pattern == "range_breakout")
        self.assertEqual(breakout.status, "target")
        self.assertAlmostEqual(breakout.net_r, 1.0)
        self.assertEqual(breakout.exit_time, cutoff.isoformat())
        self.assertEqual(breakout.features["pattern_range_breakout"], 1.0)
        self.assertEqual(breakout.features["volume_ratio_20"], 2.0)
        json.dumps(asdict(breakout), allow_nan=False)
        self.assertTrue(all(datetime.fromisoformat(s.exit_time) <= cutoff for s in samples))

    def test_future_prices_are_not_read_and_do_not_affect_features(self):
        series = sample_bars()
        cutoff = series[22].time
        before = build_train_dataset(series, "M5", ASSUMPTIONS, cutoff)

        class SealedBar:
            def __init__(self, time):
                self.time = time

            def __getattr__(self, name):
                raise AssertionError(f"future field accessed: {name}")

        series[22] = SealedBar(series[22].time)
        self.assertEqual(before, build_train_dataset(series, "M5", ASSUMPTIONS, cutoff))

        changed = sample_bars()
        changed[21] = Bar(changed[21].time, 103, 104, 95, 97, 100, 0)
        a = next(s for s in before if s.pattern == "range_breakout")
        b = next(s for s in build_train_dataset(changed, "M5", ASSUMPTIONS, cutoff)
                 if s.pattern == "range_breakout")
        self.assertEqual(a.features, b.features)
        self.assertNotEqual(a.net_r, b.net_r)

    def test_label_crossing_cutoff_is_excluded(self):
        series = sample_bars()
        result = build_train_dataset_with_diagnostics(series, "M5", ASSUMPTIONS, series[21].time)
        self.assertEqual(result.samples, [])
        self.assertGreater(result.diagnostics["excluded_incomplete_horizon"], 0)

    def test_gap_in_lookback_excludes_signal(self):
        series = sample_bars()
        old = series[10]
        series[10] = Bar(old.time + timedelta(minutes=1), old.open, old.high, old.low,
                         old.close, old.tick_volume, old.spread_points)
        result = build_train_dataset_with_diagnostics(series, "M5", ASSUMPTIONS, series[22].time)
        self.assertEqual(result.samples, [])
        self.assertGreater(result.diagnostics["excluded_lookback_gap"], 0)

    def test_gap_in_label_path_is_counted(self):
        series = sample_bars()
        old = series[21]
        series[21] = Bar(old.time + timedelta(minutes=1), old.open, old.high, old.low,
                         old.close, old.tick_volume, old.spread_points)
        result = build_train_dataset_with_diagnostics(series, "M5", ASSUMPTIONS, series[23].time)
        self.assertGreater(result.diagnostics["excluded_path_gap"], 0)
        self.assertEqual(result.diagnostics["detected_signals"], sum(
            result.diagnostics[k] for k in ("excluded_lookback_gap", "excluded_zero_atr",
                                           "excluded_incomplete_horizon", "excluded_path_gap",
                                           "labeled_signals")))

    def test_gap_after_early_target_excludes_whole_horizon(self):
        series = sample_bars()
        old = series[22]
        series[22] = Bar(old.time + timedelta(minutes=1), old.open, old.high, old.low,
                         old.close, old.tick_volume, old.spread_points)
        assumptions = Assumptions(0.01, None, 0, 0, 1, 1, 3)
        # Bar 21 already hits the target, but bar 22 has a missing interval.
        cutoff = series[23].time + timedelta(minutes=5)
        raw = simulate(series, "M5", Signal("range_breakout", 1, 20), assumptions,
                       outcome_cutoff=cutoff)
        # Shared simulator and builder both require a complete planned horizon,
        # even when the target could be reached before the missing interval.
        self.assertIsNone(raw)
        result = build_train_dataset_with_diagnostics(series, "M5", assumptions, cutoff)
        self.assertFalse(any(s.pattern == "range_breakout" and
                             s.signal_time == series[21].time.isoformat()
                             for s in result.samples))
        self.assertGreater(result.diagnostics["excluded_path_gap"], 0)

    def test_naive_cutoff_rejected(self):
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            build_train_dataset(sample_bars(), "M5", ASSUMPTIONS, datetime(2024, 1, 2))


if __name__ == "__main__":
    unittest.main()
