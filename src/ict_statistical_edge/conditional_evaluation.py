"""Fixed development-only three-outcome models; outputs never approve trading."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from math import isfinite

import numpy as np

from .block_bootstrap import bootstrap_mean_net_r
from .conditional_dataset import OUTCOME_BY_STATUS
from .data import TF_MINUTES
from .ml_evaluation import EvaluationWindow

CLASSES = ("WIN", "LOSS", "TIMEOUT")
TEMPERATURES = (0.5, 0.75, 1.0, 1.5, 2.0, 3.0)


def _time(value: str | datetime) -> datetime:
    result = datetime.fromisoformat(value.replace("Z", "+00:00")) if isinstance(value, str) else value
    if not isinstance(result, datetime) or result.tzinfo is None or result.utcoffset() is None:
        raise ValueError("timestamps must be timezone-aware")
    return result.astimezone(timezone.utc)


def softmax(logits: np.ndarray, temperature: float = 1.0) -> np.ndarray:
    """Stable three-way probabilities with explicit rejection of invalid scores."""
    values = np.asarray(logits, dtype=float)
    if values.ndim != 2 or values.shape[1] != 3 or not len(values) or not np.isfinite(values).all():
        raise ValueError("logits must be a nonempty finite n by 3 array")
    if isinstance(temperature, bool) or not isfinite(temperature) or temperature <= 0:
        raise ValueError("temperature must be finite and positive")
    with np.errstate(over="ignore", invalid="ignore"):
        shifted = (values - values.max(axis=1, keepdims=True)) / temperature
        scores = np.exp(shifted)
    probability = scores / scores.sum(axis=1, keepdims=True)
    if not np.isfinite(probability).all():
        raise ValueError("invalid probability output")
    return probability


def _log_loss(probability: np.ndarray, labels: np.ndarray) -> float:
    return float(-np.log(np.clip(probability[np.arange(len(labels)), labels], 1e-15, 1)).mean())


def probability_metrics(probability: np.ndarray, labels: np.ndarray) -> dict:
    """Descriptive multiclass scores; bins carry counts without IID intervals."""
    p, y = np.asarray(probability, dtype=float), np.asarray(labels)
    if p.ndim != 2 or p.shape[1] != 3 or not len(p) or y.shape != (len(p),):
        raise ValueError("probabilities and labels must have matching nonempty shapes")
    if not np.issubdtype(y.dtype, np.integer) or np.any((y < 0) | (y > 2)):
        raise ValueError("labels must be integer WIN/LOSS/TIMEOUT indices")
    if not np.isfinite(p).all() or np.any((p < 0) | (p > 1)) or not np.allclose(p.sum(axis=1), 1, atol=1e-12, rtol=0):
        raise ValueError("each probability row must be finite, nonnegative and sum to one")
    one_hot = np.eye(3)[y]
    confidence = p.max(axis=1)
    correct = p.argmax(axis=1) == y
    bins = np.minimum((confidence * 10).astype(int), 9)
    ece = 0.0
    reliability = {}
    for j, name in enumerate(CLASSES):
        class_bins = np.minimum((p[:, j] * 10).astype(int), 9)
        reliability[name] = []
        for b in range(10):
            members = class_bins == b
            count = int(members.sum())
            reliability[name].append({"lower": b / 10, "upper": (b + 1) / 10,
                "count": count, "mean_probability": float(p[members, j].mean()) if count else None,
                "observed_fraction": float((y[members] == j).mean()) if count else None})
    for b in range(10):
        members = bins == b
        if members.any():
            ece += float(members.mean() * abs(confidence[members].mean() - correct[members].mean()))
    return {"events": len(y), "log_loss": _log_loss(p, y),
        "multiclass_brier": float(np.mean(np.sum((p - one_hot) ** 2, axis=1))),
        "top_label_ece_10_bins": ece,
        "mean_probability": dict(zip(CLASSES, p.mean(axis=0).tolist())),
        "observed_counts": dict(zip(CLASSES, np.bincount(y, minlength=3).tolist())),
        "mean_categorical_entropy_nats": float(-np.sum(p * np.log(np.clip(p, 1e-15, 1)), axis=1).mean()),
        "classwise_reliability": reliability}


def choose_temperature(logits: np.ndarray, labels: np.ndarray) -> tuple[float, list[dict]]:
    """Select from the frozen grid on calibration labels only."""
    scores = [{"temperature": t, "log_loss": probability_metrics(softmax(logits, t), labels)["log_loss"]}
              for t in TEMPERATURES]
    return min(scores, key=lambda row: row["log_loss"])["temperature"], scores


def _fit(x: np.ndarray, labels: np.ndarray, *, mlp: bool, epochs: int,
         rate: float, seed: int) -> tuple[list[np.ndarray], dict]:
    rng = np.random.default_rng(seed)
    sizes = (x.shape[1], 8, 4, 3) if mlp else (x.shape[1], 3)
    params = []
    for n_in, n_out in zip(sizes, sizes[1:]):
        params.extend([rng.normal(0, np.sqrt(2 / n_in), (n_in, n_out)) if mlp else np.zeros((n_in, n_out)),
                       np.zeros(n_out)])
    target = np.eye(3)[labels]
    initial = _log_loss(softmax(_logits(x, params)), labels)
    for _ in range(epochs):
        activations, preactivations = [x], []
        for layer in range(len(params) // 2):
            z = activations[-1] @ params[2 * layer] + params[2 * layer + 1]
            preactivations.append(z)
            activations.append(np.maximum(z, 0) if layer < len(params) // 2 - 1 else z)
        delta = (softmax(activations[-1]) - target) / len(labels)
        gradients = [None] * len(params)
        for layer in reversed(range(len(params) // 2)):
            gradients[2 * layer] = activations[layer].T @ delta + 0.001 * params[2 * layer]
            gradients[2 * layer + 1] = delta.sum(axis=0)
            if layer:
                delta = (delta @ params[2 * layer].T) * (preactivations[layer - 1] > 0)
        for index, gradient in enumerate(gradients):
            params[index] -= rate * gradient
    return params, {"initial_training_log_loss": initial,
                    "final_training_log_loss": _log_loss(softmax(_logits(x, params)), labels)}


def _logits(x: np.ndarray, params: list[np.ndarray]) -> np.ndarray:
    for index in range(0, len(params), 2):
        x = x @ params[index] + params[index + 1]
        if index < len(params) - 2:
            x = np.maximum(x, 0)
    return x


def _selection(probability: np.ndarray, class_returns: np.ndarray, net_r: np.ndarray) -> tuple[dict, np.ndarray]:
    expected = probability @ class_returns
    selected = expected > 0
    returns = net_r[selected]
    return {"criterion": "estimated net EV > 0; diagnostic only; no trade authorization",
        "selected_events": int(selected.sum()), "selection_fraction": float(selected.mean()),
        "mean_predicted_net_r_selected": float(expected[selected].mean()) if len(returns) else None,
        "mean_realized_net_r_selected": float(returns.mean()) if len(returns) else None}, selected


def _bootstrap(events: list[tuple[datetime, float]], repetitions: int, seed: int) -> list[dict]:
    intervals = []
    for days in (1, 7):
        try:
            result = asdict(bootstrap_mean_net_r(events, block_duration=timedelta(days=days),
                                                repetitions=repetitions, seed=seed))
            result["block_duration_seconds"] = result.pop("block_duration").total_seconds()
            intervals.append({"status": "DESCRIPTIVE ONLY; no multiple-testing correction", **result})
        except ValueError as exc:
            intervals.append({"status": "UNAVAILABLE", "block_days": days, "reason": str(exc)})
    return intervals


def evaluate_conditional(samples: list, windows: list[EvaluationWindow], *,
                         max_label_horizon: timedelta = timedelta(hours=2),
                         calibration_days: int = 14, embargo: timedelta = timedelta(hours=2),
                         epochs: int = 80, learning_rate: float = 0.03, seed: int = 42,
                         min_class_events: int = 20, bootstrap_repetitions: int = 1000,
                         model_variants: tuple[str, ...] = ("logistic_m5", "mlp_m5", "mlp_m5_htf"),
                         include_pattern_direction_baseline: bool = False) -> dict:
    """Train/temperature-calibrate/evaluate separate chronological partitions.

    Future folds never choose prior-fold models, scaling, temperatures or class
    returns. Full planned horizons, rather than realized exits, determine purge.
    All net-return calculations already include the simulator's assumed costs.
    """
    if not samples or not windows:
        raise ValueError("samples and windows must be nonempty")
    available_variants = {"logistic_m5", "mlp_m5", "mlp_m5_htf"}
    if (not isinstance(model_variants, tuple) or not model_variants or
            any(not isinstance(name, str) or name not in available_variants for name in model_variants) or
            len(set(model_variants)) != len(model_variants)):
        raise ValueError("model_variants must be a nonempty tuple of distinct registered names")
    if not isinstance(include_pattern_direction_baseline, bool):
        raise ValueError("include_pattern_direction_baseline must be boolean")
    for value, name in ((epochs, "epochs"), (calibration_days, "calibration_days"),
                        (min_class_events, "min_class_events"), (bootstrap_repetitions, "bootstrap_repetitions")):
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError(f"{name} must be a positive integer")
    if bootstrap_repetitions < 2 or isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("bootstrap requires at least two repetitions and an integer seed")
    if not isfinite(learning_rate) or learning_rate <= 0:
        raise ValueError("learning_rate must be finite and positive")
    if not isinstance(max_label_horizon, timedelta) or max_label_horizon <= timedelta(0):
        raise ValueError("max_label_horizon must be positive")
    if not isinstance(embargo, timedelta) or embargo < timedelta(0):
        raise ValueError("embargo must be nonnegative")
    names = sorted(samples[0].features)
    local_names = [name for name in names if not name.startswith("htf_")]
    if not names or not local_names:
        raise ValueError("M5 feature schema must be nonempty")
    local_columns = [names.index(name) for name in local_names]
    times, planned, rows, labels, returns, ambiguous = [], [], [], [], [], []
    groups = []
    for sample in samples:
        signal, entry, exit_, plan = map(_time, (sample.signal_time, sample.entry_time,
                                               sample.exit_time, sample.planned_end_time))
        if not signal <= entry < exit_ <= plan or plan - signal != max_label_horizon:
            raise ValueError("invalid sample times or planned maximum horizon")
        if sorted(sample.features) != names:
            raise ValueError("sample feature schema differs")
        if isinstance(sample.outcome, bool) or not isinstance(sample.outcome, int) or sample.outcome not in range(3):
            raise ValueError("invalid outcome class")
        expected_sources = {"M5"} | {name.split("_")[1].upper() for name in names if name.startswith("htf_")}
        if set(sample.feature_available_at) != expected_sources:
            raise ValueError("feature availability provenance is incomplete or differs from schema")
        for source, stamp in sample.feature_available_at.items():
            available = _time(stamp)
            if source not in TF_MINUTES or not timedelta(0) <= signal - available <= timedelta(minutes=TF_MINUTES[source]):
                raise ValueError("feature became available after signal or is stale")
            if source == "M5" and available != signal:
                raise ValueError("M5 feature availability must equal the signal close")
        if sample.status not in OUTCOME_BY_STATUS or OUTCOME_BY_STATUS[sample.status] != sample.outcome:
            raise ValueError("status and outcome class differ")
        row = [float(sample.features[name]) for name in names]
        if not all(map(isfinite, row)) or not isfinite(sample.net_r):
            raise ValueError("non-finite feature or net return")
        times.append(signal)
        planned.append(plan)
        rows.append(row)
        labels.append(sample.outcome)
        returns.append(sample.net_r)
        ambiguous.append(sample.status == "ambiguous_stop")
        if include_pattern_direction_baseline:
            if (not isinstance(getattr(sample, "pattern", None), str) or not sample.pattern or
                    not isinstance(getattr(sample, "direction", None), int) or
                    isinstance(sample.direction, bool) or sample.direction not in (-1, 1)):
                raise ValueError("invalid pattern/direction baseline group")
            groups.append((sample.pattern, sample.direction))
    x, y, r = np.asarray(rows), np.asarray(labels), np.asarray(returns)
    folds, pooled = [], {}
    previous_end = None
    for window in windows:
        start, end = _time(window.start), _time(window.end)
        if start >= end or (previous_end is not None and start < previous_end):
            raise ValueError("evaluation windows must be ordered, nonoverlapping and nonempty")
        previous_end = end
        cal_start = start - timedelta(days=calibration_days)
        train_end, cal_end = cal_start - embargo, start - embargo
        train = np.array([i for i, (s, p) in enumerate(zip(times, planned)) if s < cal_start and p <= train_end], dtype=int)
        cal = np.array([i for i, (s, p) in enumerate(zip(times, planned)) if cal_start <= s < start and p <= cal_end], dtype=int)
        test = np.array([i for i, (s, p) in enumerate(zip(times, planned)) if start <= s < end and p <= end], dtype=int)
        fold = {"start": start.isoformat(), "end": end.isoformat(),
            "calibration_start": cal_start.isoformat(), "train_planned_end_cutoff": train_end.isoformat(),
            "calibration_planned_end_cutoff": cal_end.isoformat(),
            "train_events": len(train), "calibration_events": len(cal), "test_events": len(test),
            "train_class_counts": dict(zip(CLASSES, np.bincount(y[train], minlength=3).tolist())),
            "calibration_class_counts": dict(zip(CLASSES, np.bincount(y[cal], minlength=3).tolist())),
            "test_class_counts": dict(zip(CLASSES, np.bincount(y[test], minlength=3).tolist())),
            "test_all_event_mean_net_r": float(r[test].mean()) if len(test) else None,
            "excluded_train_horizon_or_embargo": sum(s < cal_start and p > train_end for s, p in zip(times, planned)),
            "excluded_calibration_horizon_or_embargo": sum(cal_start <= s < start and p > cal_end for s, p in zip(times, planned)),
            "excluded_test_horizon": sum(start <= s < end and p > end for s, p in zip(times, planned)),
            "test_ambiguous_stops": sum(ambiguous[i] for i in test)}
        if not len(test) or min(fold["train_class_counts"].values()) < min_class_events or min(fold["calibration_class_counts"].values()) < min_class_events:
            fold["status"] = "INSUFFICIENT DATA"
            folds.append(fold)
            continue
        mean, scale = x[train].mean(axis=0), x[train].std(axis=0)
        scale[scale == 0] = 1
        standardized = (x - mean) / scale
        if not np.isfinite(standardized[np.concatenate((train, cal, test))]).all():
            raise ValueError("standardization produced non-finite features")
        class_returns = np.array([r[train][y[train] == j].mean() for j in range(3)])
        fold.update({"status": "DEVELOPMENT ONLY", "scaler_mean": dict(zip(names, mean.tolist())),
            "scaler_scale": dict(zip(names, scale.tolist())),
            "training_class_mean_net_r": dict(zip(CLASSES, class_returns.tolist())), "models": {}})

        def record(name: str, probability: np.ndarray) -> dict:
            metrics = probability_metrics(probability, y[test])
            selection, mask = _selection(probability, class_returns, r[test])
            metrics["hypothetical_policy"] = selection
            collected = pooled.setdefault(name, {"p": [], "y": [], "selected": []})
            collected["p"].append(probability)
            collected["y"].append(y[test])
            collected["selected"].extend((times[index], float(r[index])) for index in test[mask])
            return metrics

        frequencies = (np.bincount(y[train], minlength=3) + 1) / (len(train) + 3)
        fold["models"]["class_frequency"] = {"forecast": record("class_frequency", np.tile(frequencies, (len(test), 1)))}
        if include_pattern_direction_baseline:
            # Laplace smoothing is fitted on training only. Unknown groups use
            # the global training reference; no test class informs the table.
            counts = {}
            for index in train:
                counts.setdefault(groups[index], np.ones(3))[y[index]] += 1
            table = {key: value / value.sum() for key, value in counts.items()}
            predictions = np.array([table.get(groups[index], frequencies) for index in test])
            fold["models"]["pattern_direction_frequency"] = {
                "training_group_probabilities": {
                    f"{key[0]}:{key[1]}": value.tolist() for key, value in sorted(table.items())},
                "forecast": record("pattern_direction_frequency", predictions)}
        for name, columns, mlp in (("logistic_m5", local_columns, False),
                                    ("mlp_m5", local_columns, True),
                                    ("mlp_m5_htf", list(range(len(names))), True)):
            if name not in model_variants:
                continue
            model_x = standardized[:, columns]
            params, convergence = _fit(model_x[train], y[train], mlp=mlp, epochs=epochs, rate=learning_rate, seed=seed)
            cal_logits, test_logits = _logits(model_x[cal], params), _logits(model_x[test], params)
            temperature, scores = choose_temperature(cal_logits, y[cal])
            fold["models"][name] = {"features": [names[c] for c in columns], **convergence,
                "temperature": temperature, "temperature_calibration_scores": scores,
                "raw": record(name + "_raw", softmax(test_logits)),
                "calibrated": record(name + "_calibrated", softmax(test_logits, temperature))}
        folds.append(fold)
    aggregate = {}
    for name, values in pooled.items():
        aggregate[name] = probability_metrics(np.concatenate(values["p"]), np.concatenate(values["y"]))
        selected = values["selected"]
        count = len(np.concatenate(values["y"]))
        aggregate[name]["hypothetical_policy"] = {
            "selected_events": len(selected), "selection_fraction": len(selected) / count,
            "mean_realized_net_r_selected": float(np.mean([v for _, v in selected])) if selected else None,
            "descriptive_block_intervals": _bootstrap(selected, bootstrap_repetitions, seed)}
    return {"decision": "NO VALIDATED EDGE / NO TRADE", "classes": list(CLASSES),
        "probability_semantics": "OHLC-policy WIN/LOSS/TIMEOUT; ambiguous bars assigned LOSS, not observed first-touch order",
        "parameters": {"epochs": epochs, "learning_rate": learning_rate, "seed": seed,
            "hidden_layers": [8, 4], "l2_gradient_coefficient": 0.001, "temperature_grid": list(TEMPERATURES),
            "calibration_days": calibration_days, "embargo_seconds": embargo.total_seconds(),
            "max_label_horizon_seconds": max_label_horizon.total_seconds(), "min_class_events": min_class_events,
            "bootstrap_repetitions": bootstrap_repetitions, "model_variants": list(model_variants),
            "include_pattern_direction_baseline": include_pattern_direction_baseline},
        "features": names, "folds": folds, "pooled": aggregate,
        "limitations": ["All dates are previously studied development history, not fresh final holdout.",
            "Overlapping pattern events are not independent trades or a portfolio.",
            "Temperature fitting and low ECE alone do not verify probability reliability.",
            "Categorical entropy is not epistemic uncertainty or a trading confidence score.",
            "Training class means are rough EV diagnostics; signed net timeout returns are included once.",
            "Bootstrap intervals are descriptive, sensitive to block length, and do not correct multiple testing."]}
