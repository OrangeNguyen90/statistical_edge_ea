"""Artificial class fixtures verify forecast controls, never financial evidence."""

from dataclasses import replace
from datetime import timedelta
import unittest
from unittest.mock import patch

from ict_statistical_edge.conditional_dataset import ConditionalSample
from ict_statistical_edge.conditional_evaluation import _fit, evaluate_conditional
from ict_statistical_edge.ml_evaluation import EvaluationWindow
from test_conditional_evaluation import BASE, samples


def data():
    return [ConditionalSample(row.signal_time, row.entry_time, row.exit_time,
        row.planned_end_time, "artificial_pattern", 1, row.features, row.outcome,
        row.net_r, row.status, False, row.feature_available_at) for row in samples()]


def evaluate(rows):
    return evaluate_conditional(rows,
        [EvaluationWindow(BASE + timedelta(days=20), BASE + timedelta(days=24))],
        max_label_horizon=timedelta(hours=1), calibration_days=2,
        embargo=timedelta(hours=1), min_class_events=1, epochs=3,
        bootstrap_repetitions=10, model_variants=("logistic_m5",),
        include_pattern_direction_baseline=True)


class EpisodeEvaluationTests(unittest.TestCase):
    def test_optional_model_controls_really_prevent_neural_fitting(self):
        with patch("ict_statistical_edge.conditional_evaluation._fit", wraps=_fit) as fit:
            result = evaluate(data())
        self.assertEqual(fit.call_count, 1)
        self.assertFalse(fit.call_args.kwargs["mlp"])
        self.assertEqual(set(result["pooled"]), {"class_frequency", "pattern_direction_frequency",
                         "logistic_m5_raw", "logistic_m5_calibrated"})

    def test_group_baseline_is_fitted_only_on_training_and_falls_back_for_new_groups(self):
        first_data = data()
        first = evaluate(first_data)["folds"][0]["models"]
        changed = list(first_data)
        for i in range(24 * 20, 24 * 24):
            changed[i] = replace(changed[i], pattern="unseen_test_pattern", outcome=0, status="target")
        second = evaluate(changed)["folds"][0]["models"]
        self.assertEqual(first["pattern_direction_frequency"]["training_group_probabilities"],
                         second["pattern_direction_frequency"]["training_group_probabilities"])
        self.assertEqual(second["class_frequency"]["forecast"]["mean_probability"],
                         second["pattern_direction_frequency"]["forecast"]["mean_probability"])

    def test_bad_optional_configuration_rejected(self):
        for variants in ((), ("unknown",), ("logistic_m5", "logistic_m5"), ["logistic_m5"]):
            with self.assertRaises(ValueError):
                evaluate_conditional(data(), [EvaluationWindow(BASE, BASE + timedelta(days=1))],
                                     model_variants=variants)


if __name__ == "__main__":
    unittest.main()
