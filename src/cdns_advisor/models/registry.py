"""Explicit model status selection; experimentation cannot alter active behavior."""

from dataclasses import dataclass

from cdns_advisor.models.base import ForecastModel
from cdns_advisor.models.historical_baseline import HistoricalBaseline
from cdns_advisor.models.logistic_probability import LogisticProbabilityModel
from cdns_advisor.models.nearest_neighbor_scenarios import NearestNeighborScenarioModel
from cdns_advisor.models.ridge_return import RidgeReturnModel


@dataclass(frozen=True)
class ModelRegistration:
    model: ForecastModel
    status: str


def build_models(active: tuple[str, ...], experimental: tuple[str, ...], horizon_sessions: int = 20) -> tuple[ModelRegistration, ...]:
    factories = {
        "historical_baseline": HistoricalBaseline,
        "logistic_probability": LogisticProbabilityModel,
        "nearest_neighbor_scenarios": NearestNeighborScenarioModel,
        "ridge_return": RidgeReturnModel,
    }
    registrations = []
    for status, names in (("active", active), ("experimental", experimental)):
        for name in names:
            if name not in factories:
                raise ValueError(f"Unknown model in configuration: {name}.")
            registrations.append(ModelRegistration(factories[name](horizon_sessions), status))
    return tuple(registrations)