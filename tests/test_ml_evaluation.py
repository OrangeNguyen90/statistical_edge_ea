from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import unittest

from ict_statistical_edge.ml_evaluation import EvaluationWindow, evaluate_walk_forward


BASE = datetime(2025, 1, 1, tzinfo=timezone.utc)


@dataclass
class Sample:
    signal_time: str
    entry_time: str
    exit_time: str
    features: dict[str, float]
    net_r: float


def sample(hour, duration=1, feature=None, net_r=1):
    signal = BASE + timedelta(hours=hour)
    return Sample(signal.isoformat(), signal.isoformat(),
                  (signal + timedelta(hours=duration)).isoformat(),
                  {"x": float(hour if feature is None else feature)}, net_r)


class WalkForwardTests(unittest.TestCase):
    def test_purges_crossing_labels_and_groups_same_timestamp(self):
        samples = [sample(0, feature=0), sample(1, duration=2, feature=100),
                   sample(1, duration=1, feature=200),
                   sample(2, feature=2, net_r=-1), sample(2, feature=4),
                   sample(3, feature=6), sample(4, feature=8)]
        result = evaluate_walk_forward(samples, [EvaluationWindow(BASE + timedelta(hours=2),
                                                                  BASE + timedelta(hours=5))],
                                       max_label_horizon=timedelta(hours=2), epochs=3)
        fold = result["folds"][0]
        self.assertEqual((fold["train_events"], fold["purged_train_events"]), (1, 1))
        self.assertEqual(fold["excluded_train_incomplete_horizon"], 2)
        self.assertEqual((fold["test_events"], fold["excluded_test_incomplete_horizon"]), (3, 1))
        self.assertEqual(fold["scaler_mean"], {"x": 0.0})
        self.assertEqual((fold["test_positive_events"], fold["test_nonpositive_events"]), (2, 1))
        self.assertEqual(fold["models"]["always_trade"]["mean_net_r_selected"], 1 / 3)
        self.assertEqual(fold["status"], "INSUFFICIENT TRAINING CLASSES")
        self.assertEqual(fold["models"]["no_trade"]["selected_events"], 0)
        self.assertNotIn("logistic", fold["models"])

    def test_future_data_does_not_change_fold_and_is_deterministic(self):
        data = [sample(i, net_r=1 if i % 2 else -1) for i in range(6)]
        window = [EvaluationWindow(BASE + timedelta(hours=3), BASE + timedelta(hours=6))]
        first = evaluate_walk_forward(data, window, max_label_horizon=timedelta(hours=1), epochs=4)
        second = evaluate_walk_forward(data + [sample(7, feature=1e6, net_r=-100)], window,
                                       max_label_horizon=timedelta(hours=1), epochs=4)
        self.assertEqual(first, second)
        self.assertIn("logistic", first["folds"][0]["models"])
        self.assertIn("mlp_2_hidden", first["folds"][0]["models"])

    def test_invalid_windows_timestamps_and_features_fail_closed(self):
        data = [sample(i) for i in range(6)]
        start, end = BASE + timedelta(hours=3), BASE + timedelta(hours=5)
        with self.assertRaises(ValueError):
            evaluate_walk_forward(data, [EvaluationWindow(start, end), EvaluationWindow(start, end)], max_label_horizon=timedelta(hours=1))
        data[0].features["x"] = float("nan")
        with self.assertRaises(ValueError):
            evaluate_walk_forward(data, [EvaluationWindow(start, end)], max_label_horizon=timedelta(hours=1))
        data[0] = sample(0)
        data[0].signal_time = "2025-01-01T00:00:00"
        with self.assertRaises(ValueError):
            evaluate_walk_forward(data, [EvaluationWindow(start, end)], max_label_horizon=timedelta(hours=1))

    def test_models_learn_a_fixed_separable_synthetic_relation(self):
        data = [sample(i, feature=1 if i % 2 else -1, net_r=1 if i % 2 else -1)
                for i in range(60)]
        window = [EvaluationWindow(BASE + timedelta(hours=40), BASE + timedelta(hours=60))]
        result = evaluate_walk_forward(data, window, max_label_horizon=timedelta(hours=1),
                                       epochs=600, learning_rate=0.1, seed=42)
        for name in ("logistic", "mlp_2_hidden"):
            with self.subTest(model=name):
                metrics = result["folds"][0]["models"][name]
                self.assertLess(metrics["brier_score"], 0.1)
                self.assertEqual(metrics["selected_events"], 10)
                self.assertEqual(metrics["mean_net_r_selected"], 1.0)

    def test_empty_fold_is_not_reported_as_success(self):
        result = evaluate_walk_forward([sample(0)], [EvaluationWindow(BASE, BASE + timedelta(hours=2))], max_label_horizon=timedelta(hours=1))
        self.assertEqual(result["folds"][0]["status"], "INSUFFICIENT DATA")


if __name__ == "__main__":
    unittest.main()
