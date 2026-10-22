"""Standardized model-to-decision inputs, independent of model implementations."""

from dataclasses import dataclass
from datetime import datetime

from cdns_advisor.models.base import PredictionResult


@dataclass(frozen=True)
class ModelDecisionInput:
    """The small, model-neutral evidence contract consumed by the decision engine."""

    source: str
    horizon_sessions: int
    expected_return: float | None
    probability_positive_return: float | None


@dataclass(frozen=True)
class DecisionContext:
    session: object
    reference_price: float | None
    reference_timestamp: object | None
    model_inputs: tuple[ModelDecisionInput, ...]
    distance_from_high_20_pct: float | None
    data_warnings: tuple[str, ...] = ()


def as_decision_input(prediction: PredictionResult) -> ModelDecisionInput:
    """Adapt the shared model prediction contract without exposing model classes."""
    return ModelDecisionInput(
        source=f"{prediction.model_name} v{prediction.model_version}",
        horizon_sessions=prediction.horizon_sessions,
        expected_return=prediction.expected_return,
        probability_positive_return=prediction.probability_positive_return,
    )