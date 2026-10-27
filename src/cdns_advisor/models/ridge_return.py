"""Regularized expected-return model with empirical residual scenarios."""

import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from cdns_advisor.models.base import ForecastModel, PredictionResult


class RidgeReturnModel(ForecastModel):
    name = "ridge_return"
    version = "1.0"
    required_features = ("return_5d", "return_20d", "rsi_14", "volatility_20d_annualized", "relative_return_vs_gspc_20d", "relative_return_vs_soxx_20d")

    def __init__(self, horizon_sessions: int = 20, alpha: float = 10.0) -> None:
        self.horizon_sessions, self.alpha = horizon_sessions, alpha
        self._pipeline = make_pipeline(StandardScaler(), Ridge(alpha=alpha))
        self._residuals: pd.Series | None = None
        self._training_rows = 0

    def fit(self, features: pd.DataFrame) -> None:
        future_return = (features["Close"].shift(-self.horizon_sessions) / features["Close"] - 1).rename("future_return")
        training = features.loc[:, self.required_features].join(future_return).dropna()
        if len(training) < 50:
            raise ValueError("Ridge model needs at least 50 complete labeled observations.")
        inputs, target = training.loc[:, self.required_features], training["future_return"]
        self._pipeline.fit(inputs, target)
        self._residuals = target - self._pipeline.predict(inputs)
        self._training_rows = len(training)

    def predict(self, features: pd.DataFrame) -> PredictionResult:
        if self._residuals is None:
            raise RuntimeError("Fit the ridge model before predicting.")
        latest = features.iloc[[-1]].loc[:, self.required_features]
        if latest.isna().any().any():
            raise ValueError("Latest feature row is incomplete; no ridge prediction is available.")
        expected = float(self._pipeline.predict(latest)[0])
        scenarios = expected + self._residuals
        reference = float(features["Close"].iloc[-1])
        quantiles = scenarios.quantile([0.1, 0.5, 0.9])
        return PredictionResult(
            self.name, self.version, reference, features.index[-1].to_pydatetime(), self.horizon_sessions,
            expected, float((scenarios > 0).mean()),
            reference * (1 + float(quantiles.loc[0.1])), reference * (1 + float(quantiles.loc[0.5])), reference * (1 + float(quantiles.loc[0.9])),
            {"training_rows": self._training_rows, "alpha": self.alpha, "residual_quantiles": {str(key): float(value) for key, value in self._residuals.quantile([0.1, 0.5, 0.9]).items()}},
        )