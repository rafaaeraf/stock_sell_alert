"""Experimental logistic model for a positive return at the forecast horizon."""

import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from cdns_advisor.models.base import ForecastModel, PredictionResult


class LogisticProbabilityModel(ForecastModel):
    name = "logistic_probability"
    version = "1.0-experimental"
    required_features = ("return_5d", "return_20d", "rsi_14", "volatility_20d_annualized", "relative_return_vs_gspc_20d", "relative_return_vs_soxx_20d")

    def __init__(self, horizon_sessions: int = 20) -> None:
        self.horizon_sessions = horizon_sessions
        self._pipeline = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1_000, random_state=0))
        self._training_rows = 0

    def fit(self, features: pd.DataFrame) -> None:
        missing = set(self.required_features) - set(features.columns)
        if missing:
            raise ValueError(f"Missing required model features: {', '.join(sorted(missing))}.")
        target = (features["Close"].shift(-self.horizon_sessions) / features["Close"] - 1 > 0).rename("target")
        training = features.loc[:, self.required_features].join(target).dropna()
        if len(training) < 50:
            raise ValueError("Logistic model needs at least 50 complete labeled observations.")
        if training["target"].nunique() < 2:
            raise ValueError("Logistic model needs both positive and non-positive historical outcomes.")
        self._pipeline.fit(training.loc[:, self.required_features], training["target"])
        self._training_rows = len(training)

    def predict(self, features: pd.DataFrame) -> PredictionResult:
        if not self._training_rows:
            raise RuntimeError("Fit the logistic model before predicting.")
        latest = features.iloc[[-1]].loc[:, self.required_features]
        if latest.isna().any().any():
            raise ValueError("Latest feature row is incomplete; no logistic prediction is available.")
        probability = float(self._pipeline.predict_proba(latest)[0, 1])
        reference_price = float(features["Close"].iloc[-1])
        return PredictionResult(
            model_name=self.name,
            model_version=self.version,
            reference_price=reference_price,
            reference_timestamp=features.index[-1].to_pydatetime(),
            horizon_sessions=self.horizon_sessions,
            expected_return=None,
            probability_positive_return=probability,
            lower_price=None,
            median_price=None,
            upper_price=None,
            diagnostics={"training_rows": self._training_rows, "label": f"positive {self.horizon_sessions}-session return"},
        )