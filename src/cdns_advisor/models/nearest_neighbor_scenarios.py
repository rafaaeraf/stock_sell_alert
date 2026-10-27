"""Experimental analogous-history scenario model using nearest feature neighbours."""

import pandas as pd
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

from cdns_advisor.models.base import ForecastModel, PredictionResult


class NearestNeighborScenarioModel(ForecastModel):
    name = "nearest_neighbor_scenarios"
    version = "1.0-experimental"
    required_features = ("return_5d", "return_20d", "rsi_14", "volatility_20d_annualized", "relative_return_vs_gspc_20d", "relative_return_vs_soxx_20d")

    def __init__(self, horizon_sessions: int = 20, neighbor_count: int = 60) -> None:
        self.horizon_sessions, self.neighbor_count = horizon_sessions, neighbor_count
        self._scaler = StandardScaler()
        self._neighbors: NearestNeighbors | None = None
        self._returns: pd.Series | None = None
        self._training_rows = 0

    def fit(self, features: pd.DataFrame) -> None:
        future_return = (features["Close"].shift(-self.horizon_sessions) / features["Close"] - 1).rename("future_return")
        training = features.loc[:, self.required_features].join(future_return).dropna()
        if len(training) < self.neighbor_count:
            raise ValueError(f"Nearest-neighbour model needs at least {self.neighbor_count} complete labeled observations.")
        transformed = self._scaler.fit_transform(training.loc[:, self.required_features])
        self._neighbors = NearestNeighbors(n_neighbors=min(self.neighbor_count, len(training))).fit(transformed)
        self._returns, self._training_rows = training["future_return"], len(training)

    def predict(self, features: pd.DataFrame) -> PredictionResult:
        if self._neighbors is None or self._returns is None:
            raise RuntimeError("Fit the nearest-neighbour model before predicting.")
        latest = features.iloc[[-1]].loc[:, self.required_features]
        if latest.isna().any().any():
            raise ValueError("Latest feature row is incomplete; no scenario prediction is available.")
        distances, indexes = self._neighbors.kneighbors(self._scaler.transform(latest))
        scenarios = self._returns.iloc[indexes[0]]
        reference = float(features["Close"].iloc[-1])
        quantiles = scenarios.quantile([0.1, 0.5, 0.9])
        return PredictionResult(
            self.name, self.version, reference, features.index[-1].to_pydatetime(), self.horizon_sessions,
            float(scenarios.mean()), float((scenarios > 0).mean()),
            reference * (1 + float(quantiles.loc[0.1])), reference * (1 + float(quantiles.loc[0.5])), reference * (1 + float(quantiles.loc[0.9])),
            {"training_rows": self._training_rows, "neighbor_count": len(scenarios), "mean_neighbor_distance": float(distances.mean()), "scenario_return_quantiles": {str(key): float(value) for key, value in quantiles.items()}},
        )