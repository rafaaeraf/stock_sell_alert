"""Experimental logistic probability model with conditional-return scenarios."""

import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from cdns_advisor.models.base import ForecastModel, PredictionResult


class LogisticProbabilityModel(ForecastModel):
    name = "logistic_probability"
    version = "1.1-experimental"
    required_features = ("return_5d", "return_20d", "rsi_14", "volatility_20d_annualized", "relative_return_vs_gspc_20d", "relative_return_vs_soxx_20d")

    def __init__(self, horizon_sessions: int = 20) -> None:
        self.horizon_sessions = horizon_sessions
        self._pipeline = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1_000, random_state=0))
        self._training_rows = 0
        self._positive_mean = self._nonpositive_mean = 0.0
        self._returns: pd.Series | None = None

    def fit(self, features: pd.DataFrame) -> None:
        future_return = (features["Close"].shift(-self.horizon_sessions) / features["Close"] - 1).rename("future_return")
        training = features.loc[:, self.required_features].join(future_return).dropna()
        target = training["future_return"] > 0
        if len(training) < 50 or target.nunique() < 2:
            raise ValueError("Logistic model needs at least 50 complete observations with both outcome classes.")
        self._pipeline.fit(training.loc[:, self.required_features], target)
        self._positive_mean = float(training.loc[target, "future_return"].mean())
        self._nonpositive_mean = float(training.loc[~target, "future_return"].mean())
        self._returns, self._training_rows = training["future_return"], len(training)

    def predict(self, features: pd.DataFrame) -> PredictionResult:
        if self._returns is None:
            raise RuntimeError("Fit the logistic model before predicting.")
        latest = features.iloc[[-1]].loc[:, self.required_features]
        if latest.isna().any().any():
            raise ValueError("Latest feature row is incomplete; no logistic prediction is available.")
        probability = float(self._pipeline.predict_proba(latest)[0, 1])
        expected = probability * self._positive_mean + (1 - probability) * self._nonpositive_mean
        reference = float(features["Close"].iloc[-1])
        quantiles = self._returns.quantile([0.1, 0.5, 0.9])
        return PredictionResult(
            self.name, self.version, reference, features.index[-1].to_pydatetime(), self.horizon_sessions,
            expected, probability, reference * (1 + float(quantiles.loc[0.1])), reference * (1 + float(quantiles.loc[0.5])), reference * (1 + float(quantiles.loc[0.9])),
            {"training_rows": self._training_rows, "positive_class_mean_return": self._positive_mean, "nonpositive_class_mean_return": self._nonpositive_mean, "label": f"positive {self.horizon_sessions}-session return"},
        )