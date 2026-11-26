"""Artificial fixtures verify software only; they are not market evidence."""

import json
import unittest
from dataclasses import asdict, replace
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from ict_statistical_edge.conditional_dataset import (
    CONTEXT_TIMEFRAMES,
    LOSS,
    TIMEOUT,
    WIN,
    build_conditional_dataset,
    build_conditional_dataset_with_diagnostics,
)
from ict_statistical_edge.data import Bar, TF_MINUTES
from ict_statistical_edge.ml_dataset import DatasetBuildResult, build_train_dataset
from ict_statistical_edge.research import Assumptions


START = datetime(2024, 1, 30, tzinfo=timezone.utc)
ASSUMPTIONS = Assumptions(0.01, None, 0, 0, 1, 1, 1)
SIGNAL_TIME = START + timedelta(minutes=105)
CUTOFF = START + timedelta(minutes=110)


def artificial_m5():
    bars = [Bar(START + timedelta(minutes=5 * i), 100, 101, 99, 100, 100, 0)
            for i in range(27)]
    bars[20] = Bar(bars[20].time, 100, 104, 99, 103, 200, 0)
    bars[21] = Bar(bars[21].time, 103, 110, 102, 108, 100, 0)
    return bars


def artificial_context(timeframe, latest_close=SIGNAL_TIME):
    interval = timedelta(minutes=TF_MINUTES[timeframe])
    bars = [Bar(latest_close - interval * (21 - i), 100, 102, 98, 100, 100, 0)
            for i in range(21)]
    bars[-1] = replace(bars[-1], high=108, close=106)
    return bars


def artificial_datasets():
    return {"M5": artificial_m5(),
            **{timeframe: artificial_context(timeframe) for timeframe in CONTEXT_TIMEFRAMES}}


def breakout(samples):
    return next(sample for sample in samples
                if sample.pattern == "range_breakout" and
                sample.signal_time == SIGNAL_TIME.isoformat())


class ConditionalDatasetTests(unittest.TestCase):
    def test_exact_close_is_available_and_horizon_is_preserved(self):
        result = build_conditional_dataset_with_diagnostics(
            artificial_datasets(), ASSUMPTIONS, CUTOFF)
        sample = breakout(result.samples)
        self.assertEqual(sample.outcome, WIN)
        self.assertEqual(sample.status, "target")
        self.assertFalse(sample.ambiguous)
        self.assertEqual(sample.planned_end_time, CUTOFF.isoformat())
        self.assertEqual(sample.features["htf_h1_body_range_20"], 1.5)
        self.assertEqual(sample.features["htf_h1_range_ratio_20"], 2.5)
        self.assertEqual(sample.features["htf_h1_age_intervals"], 0)
        self.assertEqual(sample.features["stop_atr"], 1)
        self.assertEqual(sample.features["reward_risk"], 1)
        self.assertEqual(sample.features["horizon_bars"], 1)
        self.assertEqual(sample.features["direction"], 1)
        self.assertEqual(set(sample.feature_available_at), {"M5", *CONTEXT_TIMEFRAMES})
        self.assertTrue(all(datetime.fromisoformat(value) <= SIGNAL_TIME
                            for value in sample.feature_available_at.values()))
        self.assertEqual(sample.feature_available_at["H1"], SIGNAL_TIME.isoformat())
        self.assertEqual(result.diagnostics["accepted_samples"], len(result.samples))
        self.assertEqual(result.diagnostics["candidate_samples"], sum(
            result.diagnostics[key] for key in (
                "accepted_samples", "excluded_missing_context", "excluded_stale_context",
                "excluded_zero_range_context")))
        json.dumps(asdict(sample), allow_nan=False)

    def test_context_closing_after_signal_is_hidden_even_within_visible_cutoff(self):
        datasets = artificial_datasets()
        assumptions = replace(ASSUMPTIONS, horizon_bars=4)
        cutoff = SIGNAL_TIME + timedelta(minutes=20)
        future = Bar(SIGNAL_TIME, 100, 110, 90, 105, 100, 0)
        datasets["M15"].append(future)
        before = breakout(build_conditional_dataset(datasets, assumptions, cutoff))
        datasets["M15"][-1] = replace(future, high=10000, low=1, close=9000)
        after = breakout(build_conditional_dataset(datasets, assumptions, cutoff))
        self.assertEqual(before.features, after.features)
        self.assertEqual(before.feature_available_at, after.feature_available_at)
        self.assertEqual(before.feature_available_at["M15"], SIGNAL_TIME.isoformat())

    def test_one_microsecond_before_close_uses_previous_context(self):
        datasets = artificial_datasets()
        interval = timedelta(minutes=15)
        old_close = SIGNAL_TIME - timedelta(microseconds=1)
        # The previous closed candle has 20 predecessors. A distinct final
        # candle closes one microsecond before the M5 signal.
        datasets["M15"] = artificial_context("M15", old_close - interval)
        last = datasets["M15"][-1]
        datasets["M15"].append(replace(last, time=old_close - interval,
                                               high=120, close=119))
        # Here that additional candle closes just before the signal and is
        # available. Move it two microseconds later to cross the exact boundary.
        available = breakout(build_conditional_dataset(datasets, ASSUMPTIONS, CUTOFF))
        self.assertGreater(available.features["htf_m15_body_range_20"], 4)
        datasets["M15"][-1] = replace(datasets["M15"][-1],
                                      time=datasets["M15"][-1].time + timedelta(microseconds=2))
        # The prior candle is one interval + one microsecond old, so rejecting
        # stale context is safer than using the still-unclosed newest candle.
        result = build_conditional_dataset_with_diagnostics(datasets, ASSUMPTIONS, CUTOFF)
        self.assertFalse(any(sample.signal_time == SIGNAL_TIME.isoformat()
                             for sample in result.samples))
        self.assertGreater(result.diagnostics["excluded_stale_context_M15"], 0)

    def test_future_suffix_ohlc_is_never_accessed_and_results_do_not_change(self):
        datasets = artificial_datasets()
        before = build_conditional_dataset_with_diagnostics(datasets, ASSUMPTIONS, CUTOFF)

        class SealedBar:
            def __init__(self, time):
                self.time = time

            def __getattr__(self, name):
                raise AssertionError(f"future field accessed: {name}")

        datasets["M5"][22:] = [SealedBar(CUTOFF)]
        for timeframe in CONTEXT_TIMEFRAMES:
            datasets[timeframe].append(SealedBar(SIGNAL_TIME))
        after = build_conditional_dataset_with_diagnostics(datasets, ASSUMPTIONS, CUTOFF)
        self.assertEqual(before, after)

    def test_one_interval_old_context_is_accepted_but_older_is_rejected(self):
        datasets = artificial_datasets()
        interval = timedelta(minutes=TF_MINUTES["H1"])
        datasets["H1"] = artificial_context("H1", SIGNAL_TIME - interval)
        sample = breakout(build_conditional_dataset(datasets, ASSUMPTIONS, CUTOFF))
        self.assertEqual(sample.features["htf_h1_age_intervals"], 1)
        datasets["H1"] = artificial_context(
            "H1", SIGNAL_TIME - interval - timedelta(microseconds=1))
        result = build_conditional_dataset_with_diagnostics(datasets, ASSUMPTIONS, CUTOFF)
        self.assertEqual(result.samples, [])
        self.assertEqual(result.diagnostics["excluded_stale_context"],
                         result.diagnostics["candidate_samples"])
        self.assertEqual(result.diagnostics["excluded_stale_context_H1"],
                         result.diagnostics["candidate_samples"])

    def test_missing_preceding_context_and_zero_range_fail_closed(self):
        for issue in ("missing", "zero_range"):
            with self.subTest(issue=issue):
                datasets = artificial_datasets()
                if issue == "missing":
                    datasets["D1"] = datasets["D1"][1:]
                else:
                    datasets["D1"] = [replace(bar, open=100, high=100, low=100, close=100)
                                      for bar in datasets["D1"]]
                result = build_conditional_dataset_with_diagnostics(datasets, ASSUMPTIONS, CUTOFF)
                self.assertEqual(result.samples, [])
                self.assertGreater(result.diagnostics[f"excluded_{issue}_context_D1"], 0)

    def test_historical_context_gaps_are_explicit_observed_bar_features(self):
        datasets = artificial_datasets()
        interval = timedelta(minutes=TF_MINUTES["D1"])
        datasets["D1"][:10] = [replace(bar, time=bar.time - 2 * interval)
                                for bar in datasets["D1"][:10]]
        result = build_conditional_dataset_with_diagnostics(datasets, ASSUMPTIONS, CUTOFF)
        sample = breakout(result.samples)
        self.assertEqual(sample.features["htf_d1_gap_count_20"], 1)
        self.assertEqual(result.diagnostics["accepted_with_htf_gaps"], len(result.samples))
        self.assertEqual(result.diagnostics["accepted_with_htf_gaps_D1"], len(result.samples))

    def test_status_mapping_keeps_timeout_and_ambiguity_distinct_from_net_return(self):
        # Synthetic label fixture verifies mapping independently from price-path
        # simulation. Targets may become unprofitable after costs; positive
        # timeout returns still belong to TIMEOUT.
        candidate = next(sample for sample in build_train_dataset(
            artificial_m5(), "M5", ASSUMPTIONS, CUTOFF) if sample.pattern == "range_breakout")
        expected = {"target": WIN, "target_gap": WIN, "stop": LOSS,
                    "stop_gap": LOSS, "ambiguous_stop": LOSS, "timeout": TIMEOUT}
        candidates = [replace(candidate, status=status,
                              net_r=0.5 if status == "timeout" else -0.1)
                      for status in expected]
        base = DatasetBuildResult(candidates, {"labeled_signals": len(candidates)})
        with patch("ict_statistical_edge.conditional_dataset.build_train_dataset_with_diagnostics",
                   return_value=base):
            result = build_conditional_dataset_with_diagnostics(
                artificial_datasets(), ASSUMPTIONS, CUTOFF)
        self.assertEqual([(sample.status, sample.outcome) for sample in result.samples],
                         list(expected.items()))
        self.assertEqual([sample.ambiguous for sample in result.samples],
                         [False, False, False, False, True, False])
        self.assertEqual(result.diagnostics["accepted_ambiguous_stops"], 1)

    def test_entry_price_and_execution_spread_do_not_become_features(self):
        datasets = artificial_datasets()
        before = breakout(build_conditional_dataset(datasets, ASSUMPTIONS, CUTOFF))
        datasets["M5"][21] = replace(datasets["M5"][21], open=108, spread_points=10)
        after = breakout(build_conditional_dataset(datasets, ASSUMPTIONS, CUTOFF))
        self.assertEqual(before.features, after.features)
        self.assertNotEqual(before.net_r, after.net_r)

    def test_invalid_visible_inputs_and_configuration_are_rejected(self):
        datasets = artificial_datasets()
        datasets["H1"][-1] = replace(datasets["H1"][-1], close=float("nan"))
        with self.assertRaisesRegex(ValueError, "invalid OHLC"):
            build_conditional_dataset(datasets, ASSUMPTIONS, CUTOFF)
        with self.assertRaisesRegex(ValueError, "required timeframes"):
            build_conditional_dataset({"M5": artificial_m5()}, ASSUMPTIONS, CUTOFF)
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            build_conditional_dataset(artificial_datasets(), ASSUMPTIONS, CUTOFF.replace(tzinfo=None))
        with self.assertRaisesRegex(ValueError, "positive integer"):
            build_conditional_dataset(artificial_datasets(),
                                      replace(ASSUMPTIONS, horizon_bars=1.5), CUTOFF)

    def test_non_finite_derived_context_scale_is_rejected(self):
        datasets = artificial_datasets()
        datasets["H4"][:-1] = [replace(bar, high=1e308)
                                 for bar in datasets["H4"][:-1]]
        with self.assertRaisesRegex(ValueError, "non-finite conditioning scale"):
            build_conditional_dataset(datasets, ASSUMPTIONS, CUTOFF)


if __name__ == "__main__":
    unittest.main()
