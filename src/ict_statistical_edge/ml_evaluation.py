"""Exploratory chronological ML evaluation; never a trading approval.

The optional NumPy dependency is imported only by this module. All features and
labels are candidate events, not a portfolio or independent observations.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from math import isfinite

import numpy as np


@dataclass(frozen=True)
class EvaluationWindow:
    """Half-open interval of signal close times; all times must be aware."""

    start: datetime
    end: datetime


def _time(value: str | datetime) -> datetime:
    result = datetime.fromisoformat(value.replace("Z", "+00:00")) if isinstance(value, str) else value
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError("timestamps must be timezone-aware")
    return result


def _probability(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30.0, 30.0)))


def _fit_logistic(x: np.ndarray, y: np.ndarray, epochs: int, rate: float) -> tuple[np.ndarray, float]:
    weights = np.zeros(x.shape[1])
    bias = 0.0
    for _ in range(epochs):
        error = _probability(x @ weights + bias) - y
        weights -= rate * ((x.T @ error) / len(y) + 0.001 * weights)
        bias -= rate * float(error.mean())
    return weights, bias


def _fit_mlp(x: np.ndarray, y: np.ndarray, epochs: int, rate: float, seed: int) -> tuple[np.ndarray, ...]:
    """Two hidden layers, full-batch gradient descent, fixed architecture."""
    rng = np.random.default_rng(seed)
    w1 = rng.normal(0, np.sqrt(2 / x.shape[1]), (x.shape[1], 8))
    w2 = rng.normal(0, np.sqrt(2 / 8), (8, 4))
    w3 = rng.normal(0, np.sqrt(2 / 4), (4, 1))
    b1, b2, b3 = np.zeros(8), np.zeros(4), np.zeros(1)
    target = y[:, None]
    for _ in range(epochs):
        z1 = x @ w1 + b1
        a1 = np.maximum(z1, 0)
        z2 = a1 @ w2 + b2
        a2 = np.maximum(z2, 0)
        error = (_probability(a2 @ w3 + b3) - target) / len(y)
        grad3 = a2.T @ error + 0.001 * w3
        delta2 = (error @ w3.T) * (z2 > 0)
        grad2 = a1.T @ delta2 + 0.001 * w2
        delta1 = (delta2 @ w2.T) * (z1 > 0)
        grad1 = x.T @ delta1 + 0.001 * w1
        w3 -= rate * grad3
        w2 -= rate * grad2
        w1 -= rate * grad1
        b3 -= rate * error.sum(axis=0)
        b2 -= rate * delta2.sum(axis=0)
        b1 -= rate * delta1.sum(axis=0)
    return w1, b1, w2, b2, w3, b3


def _predict_mlp(x: np.ndarray, params: tuple[np.ndarray, ...]) -> np.ndarray:
    w1, b1, w2, b2, w3, b3 = params
    return _probability(np.maximum(np.maximum(x @ w1 + b1, 0) @ w2 + b2, 0) @ w3 + b3).ravel()


def _metrics(probability: np.ndarray, net_r: np.ndarray, *, select_all: bool = False) -> dict:
    # net_r from the simulator already includes its assumed execution costs.
    selected = np.ones(len(net_r), dtype=bool) if select_all else probability >= 0.5
    returns = net_r[selected]
    positive = net_r > 0
    gross_loss = float(-returns[returns < 0].sum())
    return {
        "brier_score": float(np.mean((probability - positive) ** 2)),
        "selected_events": int(selected.sum()),
        "selection_fraction": float(selected.mean()),
        "mean_net_r_selected": float(returns.mean()) if len(returns) else None,
        "profit_factor_selected": float(returns[returns > 0].sum() / gross_loss) if gross_loss else None,
    }


def evaluate_walk_forward(samples: list, windows: list[EvaluationWindow], *, max_label_horizon: timedelta,
                          epochs: int = 80, learning_rate: float = 0.03,
                          seed: int = 42) -> dict:
    """Evaluate fixed models without fitting on each window or crossing its end.

    Training requires signal_time < window.start and the full planned horizon
    to end by window.start, as well as exit_time <= window.start.
    Testing requires signal_time within [start, end), and its full planned
    horizon, independent of observed exit, to end by the boundary.
    Same-time events therefore cannot land in different partitions. Windows must
    be strictly ordered and non-overlapping. Caller owns and freezes windows.
    """
    if not samples or not windows:
        raise ValueError("samples and evaluation windows must be nonempty")
    if not isinstance(max_label_horizon, timedelta) or max_label_horizon <= timedelta(0):
        raise ValueError("max_label_horizon must be a positive timedelta")
    if isinstance(epochs, bool) or not isinstance(epochs, int) or epochs < 1:
        raise ValueError("epochs must be a positive integer")
    if not isfinite(learning_rate) or learning_rate <= 0:
        raise ValueError("learning_rate must be finite and positive")
    feature_names = sorted(samples[0].features)
    if not feature_names:
        raise ValueError("at least one feature is required")
    signal_times, exit_times, rows, returns = [], [], [], []
    for sample in samples:
        signal, entry, end = map(_time, (sample.signal_time, sample.entry_time, sample.exit_time))
        if not signal <= entry < end:
            raise ValueError("sample times must satisfy signal <= entry < exit")
        if end - signal > max_label_horizon:
            raise ValueError("label exceeds declared maximum horizon")
        if sorted(sample.features) != feature_names:
            raise ValueError("feature schema differs between samples")
        row = [float(sample.features[name]) for name in feature_names]
        value = float(sample.net_r)
        if not all(isfinite(item) for item in row) or not isfinite(value):
            raise ValueError("non-finite feature or label")
        signal_times.append(signal)
        exit_times.append(end)
        rows.append(row)
        returns.append(value)
    x_all = np.asarray(rows, dtype=float)
    r_all = np.asarray(returns, dtype=float)
    folds = []
    previous_end = None
    for window in windows:
        start, end = _time(window.start), _time(window.end)
        if start >= end or (previous_end is not None and start < previous_end):
            raise ValueError("windows must be ordered, non-overlapping and nonempty")
        previous_end = end
        train = np.array([i for i, (s, e) in enumerate(zip(signal_times, exit_times))
                          if s < start and s + max_label_horizon <= start and e <= start], dtype=int)
        test = np.array([i for i, (s, e) in enumerate(zip(signal_times, exit_times))
                         if start <= s < end and s + max_label_horizon <= end and e <= end], dtype=int)
        purged_train = sum(s < start and e > start for s, e in zip(signal_times, exit_times))
        purged_test = sum(start <= s < end and e > end for s, e in zip(signal_times, exit_times))
        fold = {"start": start.isoformat(), "end": end.isoformat(), "train_events": len(train),
                "test_events": len(test), "purged_train_events": purged_train, "purged_test_events": purged_test,
                "excluded_train_incomplete_horizon": sum(s < start and s + max_label_horizon > start for s in signal_times),
                "excluded_test_incomplete_horizon": sum(start <= s < end and s + max_label_horizon > end for s in signal_times)}
        if not len(train) or not len(test):
            fold["status"] = "INSUFFICIENT DATA"
            folds.append(fold)
            continue
        mean = x_all[train].mean(axis=0)
        scale = x_all[train].std(axis=0)
        scale[scale == 0] = 1.0
        x_train = (x_all[train] - mean) / scale
        x_test = (x_all[test] - mean) / scale
        if not np.isfinite(x_train).all() or not np.isfinite(x_test).all():
            raise ValueError("standardized features are non-finite")
        y_train = (r_all[train] > 0).astype(float)
        baseline = np.full(len(test), y_train.mean())
        fold.update({"status": "EXPLORATORY ONLY", "train_positive_fraction": float(y_train.mean()),
                     "train_positive_events": int(y_train.sum()),
                     "train_nonpositive_events": int(len(y_train) - y_train.sum()),
                     "test_positive_events": int((r_all[test] > 0).sum()),
                     "test_nonpositive_events": int((r_all[test] <= 0).sum()),
                     "scaler_mean": dict(zip(feature_names, mean.tolist())),
                     "scaler_scale": dict(zip(feature_names, scale.tolist())),
                     "models": {
                         "no_trade": {"selected_events": 0, "selection_fraction": 0.0,
                                      "mean_net_r_selected": None, "profit_factor_selected": None},
                         "always_trade": _metrics(baseline, r_all[test], select_all=True),
                     }})
        if np.unique(y_train).size < 2:
            fold["status"] = "INSUFFICIENT TRAINING CLASSES"
        else:
            weights, bias = _fit_logistic(x_train, y_train, epochs, learning_rate)
            mlp = _fit_mlp(x_train, y_train, epochs, learning_rate, seed)
            logistic_prediction = _probability(x_test @ weights + bias)
            mlp_prediction = _predict_mlp(x_test, mlp)
            if not np.isfinite(logistic_prediction).all() or not np.isfinite(mlp_prediction).all():
                raise ValueError("model predictions are non-finite")
            fold["models"]["logistic"] = _metrics(logistic_prediction, r_all[test])
            fold["models"]["mlp_2_hidden"] = _metrics(mlp_prediction, r_all[test])
        folds.append(fold)
    return {"validation_status": "NO VALIDATED EDGE", "label": "net_r > 0; costs already included",
            "unit": "candidate event; overlapping signals are not a portfolio",
            "features": feature_names, "parameters": {"epochs": epochs, "learning_rate": learning_rate,
            "seed": seed, "selection_probability": 0.5, "mlp_hidden_layers": [8, 4],
            "mlp_hidden_activation": "relu", "output_activation": "sigmoid",
            "objective": "binary cross entropy", "optimizer": "full batch gradient descent",
            "weight_l2_gradient_coefficient": 0.001,
            "preprocessing": "per-fold training mean and population standard deviation; zero scale becomes one",
            "max_label_horizon_seconds": max_label_horizon.total_seconds()}, "folds": folds}
