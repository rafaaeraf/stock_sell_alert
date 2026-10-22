"""Provider- and CLI-independent model contracts."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import pandas as pd


@dataclass(frozen=True)
class PredictionResult:
    model_name: str
    model_version: str
    reference_price: float
    reference_timestamp: datetime
    horizon_sessions: int
    expected_return: float | None
    probability_positive_return: float | None
    lower_price: float | None
    median_price: float | None
    upper_price: float | None
    diagnostics: dict[str, Any] = field(default_factory=dict)


class ForecastModel(ABC):
    """A fit/predict contract shared by active and experimental models."""

    name: str
    version: str
    required_features: tuple[str, ...]

    @abstractmethod
    def fit(self, features: pd.DataFrame) -> None:
        """Fit using data available no later than the chosen training cutoff."""

    @abstractmethod
    def predict(self, features: pd.DataFrame) -> PredictionResult:
        """Predict from the final, point-in-time feature row."""