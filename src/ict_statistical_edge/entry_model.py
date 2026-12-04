"""Schema/target/provenance gate for future registered entry ML or neural models.

This validates declared bindings, not authenticity, calibration or model skill.
No weights are loaded, probabilities fabricated, or orders authorized here.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from math import isclose

from .entry import EntryDecision, FEATURE_SCHEMA, SCHEMA_SHA256, number
from .point_in_time import digest
from .signal_runtime import utc

CLASSES = ("WIN", "LOSS", "TIMEOUT")
TARGET = "candidate_barriers_full_horizon_v1"


@dataclass(frozen=True)
class ModelBinding:
    model_sha256: str
    preprocessing_sha256: str
    calibration_sha256: str
    policy_sha256: str
    schema_sha256: str
    target: str
    classes: tuple[str, ...]
    horizon_seconds: int
    train_last_horizon_end: datetime
    calibration_start: datetime
    calibration_last_horizon_end: datetime
    fitted_at: datetime
    training_source_sha256: tuple[str, ...]

    def __post_init__(self) -> None:
        for value in (self.model_sha256, self.preprocessing_sha256, self.calibration_sha256,
                      self.policy_sha256, self.schema_sha256):
            digest(value)
        if self.schema_sha256 != SCHEMA_SHA256 or self.classes != CLASSES or self.target != TARGET:
            raise ValueError("incompatible entry schema, class order or target")
        if type(self.horizon_seconds) is not int or not 0 < self.horizon_seconds <= 86400:
            raise ValueError("full horizon must be 1..86400 seconds")
        if not isinstance(self.training_source_sha256, tuple) or not self.training_source_sha256:
            raise ValueError("immutable nonempty training source hashes required")
        for value in self.training_source_sha256:
            digest(value)
        for key in ("train_last_horizon_end", "calibration_start", "calibration_last_horizon_end", "fitted_at"):
            object.__setattr__(self, key, utc(getattr(self, key)))
        if not (self.train_last_horizon_end < self.calibration_start
                < self.calibration_last_horizon_end <= self.fitted_at):
            raise ValueError("training/calibration full horizons overlap or invalid fit time")


@dataclass(frozen=True)
class Prediction:
    model_sha256: str
    candidate_sha256: str
    feature_sha256: str
    policy_sha256: str
    schema_sha256: str
    target: str
    classes: tuple[str, ...]
    produced_at: datetime
    horizon_end: datetime
    probabilities: tuple[float, ...]

    def __post_init__(self) -> None:
        for value in (self.model_sha256, self.candidate_sha256, self.feature_sha256,
                      self.policy_sha256, self.schema_sha256):
            digest(value)
        for key in ("produced_at", "horizon_end"):
            object.__setattr__(self, key, utc(getattr(self, key)))
        if (not isinstance(self.probabilities, tuple) or len(self.probabilities) != 3
                or any(not 0 <= number(p) <= 1 for p in self.probabilities)
                or not isclose(sum(self.probabilities), 1.0, rel_tol=0, abs_tol=1e-9)):
            raise ValueError("invalid three-way probabilities")


@dataclass(frozen=True)
class PredictionAssessment:
    compatible: bool
    reason: str
    probabilities: tuple[float, ...] | None = None

    @property
    def execution_allowed(self) -> bool:
        return False


def assess_prediction(decision: EntryDecision, binding: ModelBinding | None,
                      prediction: Prediction | None) -> PredictionAssessment:
    """Abstain on missing/incompatible output; independent risk stays external.

    Cutoffs denote full planned label-horizon ends, not observed early exits.
    Binding verification cannot prove that an external trainer obeyed its metadata.
    """
    def reject(reason: str) -> PredictionAssessment:
        return PredictionAssessment(False, reason)

    if not isinstance(decision, EntryDecision):
        return reject("invalid_decision")
    packet, candidate = decision.features, decision.candidate
    if packet is None or candidate is None or decision.reason != "structural_candidate_only":
        return reject("structural_gate_failed")
    if binding is None or prediction is None:
        return reject("model_or_prediction_unavailable")
    if not isinstance(binding, ModelBinding) or not isinstance(prediction, Prediction):
        return reject("unvalidated_model_or_prediction")
    if (packet.schema_sha256 != SCHEMA_SHA256 or len(packet.values) != len(FEATURE_SCHEMA)
            or packet.signal_time != decision.signal_time
            or any(s.available_at > decision.signal_time for s in packet.sources)
            or candidate.feature_sha256 != packet.sha256):
        return reject("feature_contract_mismatch")
    if (binding.policy_sha256 != decision.policy_sha256
            or packet.policy_sha256 != decision.policy_sha256
            or prediction.policy_sha256 != decision.policy_sha256
            or prediction.schema_sha256 != binding.schema_sha256
            or prediction.model_sha256 != binding.model_sha256
            or prediction.classes != binding.classes or prediction.target != binding.target):
        return reject("model_contract_mismatch")
    if prediction.candidate_sha256 != candidate.sha256 or prediction.feature_sha256 != packet.sha256:
        return reject("candidate_or_feature_mismatch")
    if binding.fitted_at > decision.signal_time:
        return reject("model_unavailable_at_signal")
    if not candidate.quote.time <= prediction.produced_at <= decision.observed_at:
        return reject("prediction_outside_observation")
    if prediction.horizon_end != candidate.quote.time + timedelta(seconds=binding.horizon_seconds):
        return reject("full_horizon_mismatch")
    return PredictionAssessment(True, "compatible_research_probability_only", prediction.probabilities)
