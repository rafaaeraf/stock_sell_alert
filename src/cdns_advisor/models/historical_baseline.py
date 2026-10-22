"""Empirical historical-return baseline for comparison, not a trading strategy."""

import numpy as np
import pandas as pd

from cdns_advisor.models.base import ForecastModel, PredictionResult


class HistoricalBaseline(ForecastModel):
    name = "historical_baseline"
    version = "1.0"
    required_features = ("Close",)

    def __init__(self, horizon_sessions: int = 20) -> None:
        self.horizon_sessions = horizon_sessions
        self._returns: pd.Series | None = None

    def fit(self, features: pd.DataFrame) -> None:
        self._returns = features["Close"].pct_change(self.horizon_sessions, fill_method=None).dropna()
        if self._returns.empty:
            raise ValueError("Historical baseline needs more rows than its forecast horizon.")

    def predict(self, features: pd.DataFrame) -> PredictionResult:
        if self._returns is None:
            raise RuntimeError("Fit the historical baseline before predicting.")
        latest = features.iloc[-1]
        reference_price = float(latest["Close"])
        quantiles = self._returns.quantile([0.1, 0.5, 0.9])
        return PredictionResult(
            model_name=self.name,
            model_version=self.version,
            reference_price=reference_price,
            reference_timestamp=features.index[-1].to_pydatetime(),
            horizon_sessions=self.horizon_sessions,
            expected_return=float(self._returns.mean()),
            probability_positive_return=float((self._returns > 0).mean()),
            lower_price=reference_price * (1 + float(quantiles.loc[0.1])),
            median_price=reference_price * (1 + float(quantiles.loc[0.5])),
            upper_price=reference_price * (1 + float(quantiles.loc[0.9])),
            diagnostics={"sample_size": len(self._returns), "return_quantiles": {str(k): float(v) for k, v in quantiles.items()}},
        )