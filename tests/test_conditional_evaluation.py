"""Artificial fixtures test implementation, not market predictability."""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
import unittest

import numpy as np

from ict_statistical_edge.conditional_evaluation import (
    _fit, _logits, choose_temperature, evaluate_conditional, probability_metrics, softmax,
)
from ict_statistical_edge.ml_evaluation import EvaluationWindow

BASE = datetime(2025, 1, 1, tzinfo=timezone.utc)


@dataclass(frozen=True)
class FixtureSample:
    signal_time: str
    entry_time: str
    exit_time: str
    planned_end_time: str
    features: dict
    feature_available_at: dict
    outcome: int
    net_r: float
    status: str


def samples():
    result = []
    for hour in range(24 * 26):
        stamp = BASE + timedelta(hours=hour)
        label = hour % 3
        features = {"x0": float(label == 0), "x1": float(label == 1), "x2": float(label == 2),
                    "htf_H1_momentum": float(label - 1)}
        result.append(FixtureSample(stamp.isoformat(), stamp.isoformat(),
            (stamp + timedelta(minutes=5)).isoformat(), (stamp + timedelta(hours=1)).isoformat(),
            features, {"M5": stamp.isoformat(), "H1": stamp.isoformat()}, label,
            (1.8, -1.2, -0.1)[label], ("target", "stop", "timeout")[label]))
    return result


def evaluate(data):
    return evaluate_conditional(data, [EvaluationWindow(BASE + timedelta(days=20), BASE + timedelta(days=24))],
        max_label_horizon=timedelta(hours=1), calibration_days=2, embargo=timedelta(hours=1),
        min_class_events=1, epochs=5, bootstrap_repetitions=20)


class ConditionalEvaluationTests(unittest.TestCase):
    def test_three_class_scores_and_probability_contract(self):
        probability = softmax(np.array([[1000, 0, -1000], [0, 1000, -1000], [-1000, 0, 1000]]))
        np.testing.assert_allclose(probability.sum(axis=1), 1)
        metrics = probability_metrics(probability, np.array([0, 1, 2]))
        self.assertAlmostEqual(metrics["multiclass_brier"], 0)
        self.assertAlmostEqual(metrics["log_loss"], 0)
        self.assertEqual(metrics["observed_counts"], {"WIN": 1, "LOSS": 1, "TIMEOUT": 1})
        for bad in (np.array([[0.2, 0.2, 0.2]]), np.array([[np.nan, 0, 1]]), np.array([[-0.1, 0.1, 1]])):
            with self.assertRaises(ValueError):
                probability_metrics(bad, np.array([0]))
        with self.assertRaises(ValueError):
            softmax(np.array([[np.inf, 0, 0]]))

    def test_temperature_uses_calibration_loss_and_normalizes(self):
        logits = np.array([[5, 0, 0], [5, 0, 0], [5, 0, 0]])
        temperature, scores = choose_temperature(logits, np.array([0, 1, 2]))
        self.assertEqual(temperature, 3)
        self.assertEqual(temperature, min(scores, key=lambda row: row["log_loss"])["temperature"])
        np.testing.assert_allclose(softmax(logits, temperature).sum(axis=1), 1)

    def test_chronological_partitions_purge_planned_horizon_and_embargo(self):
        result = evaluate(samples())
        fold = result["folds"][0]
        self.assertEqual((fold["train_events"], fold["calibration_events"], fold["test_events"]), (431, 47, 96))
        self.assertEqual(fold["excluded_train_horizon_or_embargo"], 1)
        self.assertEqual(fold["excluded_calibration_horizon_or_embargo"], 1)
        self.assertNotIn("htf_H1_momentum", fold["models"]["mlp_m5"]["features"])
        self.assertIn("htf_H1_momentum", fold["models"]["mlp_m5_htf"]["features"])
        self.assertEqual(result["decision"], "NO VALIDATED EDGE / NO TRADE")

    def test_future_suffix_does_not_change_prior_fold(self):
        data = samples()
        first = evaluate(data)
        for i in range(24 * 24, len(data)):
            data[i] = replace(data[i], features={name: value * 100 for name, value in data[i].features.items()},
                              outcome=0, net_r=-1000, status="target")
        self.assertEqual(first, evaluate(data))

    def test_test_outcomes_cannot_fit_scaler_models_or_temperatures(self):
        data = samples()
        first = evaluate(data)["folds"][0]
        for i in range(24 * 20, 24 * 24):
            label = (data[i].outcome + 1) % 3
            data[i] = replace(data[i], outcome=label, net_r=1000, status=("target", "stop", "timeout")[label])
        second = evaluate(data)["folds"][0]
        self.assertEqual(first["scaler_mean"], second["scaler_mean"])
        self.assertEqual(first["training_class_mean_net_r"], second["training_class_mean_net_r"])
        for name in ("logistic_m5", "mlp_m5", "mlp_m5_htf"):
            self.assertEqual(first["models"][name]["temperature"], second["models"][name]["temperature"])
            self.assertEqual(first["models"][name]["temperature_calibration_scores"], second["models"][name]["temperature_calibration_scores"])
            self.assertEqual(first["models"][name]["calibrated"]["mean_probability"], second["models"][name]["calibrated"]["mean_probability"])

    def test_invalid_inputs_and_insufficient_classes_fail_closed(self):
        data = samples()
        invalid = replace(data[0], feature_available_at={"H1": (BASE + timedelta(seconds=1)).isoformat()})
        with self.assertRaises(ValueError):
            evaluate([invalid] + data[1:])
        with self.assertRaises(ValueError):
            evaluate([replace(data[0], planned_end_time=(BASE + timedelta(minutes=5)).isoformat())] + data[1:])
        with self.assertRaises(ValueError):
            evaluate([replace(data[0], features={"x0": float("nan")})] + data[1:])
        for bad in (replace(data[0], feature_available_at={}), replace(data[0], outcome=1)):
            with self.assertRaises(ValueError):
                evaluate([bad] + data[1:])
        one_class = [replace(row, outcome=0, status="target") for row in data]
        result = evaluate(one_class)
        self.assertEqual(result["folds"][0]["status"], "INSUFFICIENT DATA")
        self.assertEqual(result["pooled"], {})

    def test_models_learn_three_separable_fixture_classes(self):
        labels = np.tile(np.arange(3), 30)
        x = np.eye(3)[labels] * 2 - 1
        for mlp in (False, True):
            with self.subTest(mlp=mlp):
                params, convergence = _fit(x, labels, mlp=mlp, epochs=250, rate=0.1, seed=42)
                predicted = softmax(_logits(x, params))
                self.assertLess(probability_metrics(predicted, labels)["log_loss"], 0.2)
                np.testing.assert_array_equal(predicted.argmax(axis=1), labels)
                self.assertLess(convergence["final_training_log_loss"], convergence["initial_training_log_loss"])


if __name__ == "__main__":
    unittest.main()
