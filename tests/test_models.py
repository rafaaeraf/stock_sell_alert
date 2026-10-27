import pandas as pd
import pytest

from cdns_advisor.features.market_context import add_market_context
from cdns_advisor.features.technical import calculate_technical_features
from cdns_advisor.models.historical_baseline import HistoricalBaseline
from cdns_advisor.models.logistic_probability import LogisticProbabilityModel
from cdns_advisor.models.nearest_neighbor_scenarios import NearestNeighborScenarioModel
from cdns_advisor.models.ridge_return import RidgeReturnModel
from cdns_advisor.models.registry import build_models


def _features(length: int = 320) -> pd.DataFrame:
    index = pd.date_range("2024-01-01", periods=length, freq="B", tz="America/New_York")
    movement = [100 + day * 0.2 + (day % 17 - 8) * 0.8 for day in range(length)]
    close = pd.Series(movement, index=index)
    prices = pd.DataFrame({"Open": close - 0.3, "High": close + 1, "Low": close - 1, "Close": close, "Volume": 1_000_000}, index=index)
    return add_market_context(calculate_technical_features(prices), {"^GSPC": prices * 0.8, "SOXX": prices * 1.2})


def test_historical_baseline_returns_distribution_summary():
    model = HistoricalBaseline(horizon_sessions=20); model.fit(_features()); result = model.predict(_features())
    assert result.model_name == "historical_baseline"
    assert result.lower_price <= result.median_price <= result.upper_price


@pytest.mark.parametrize("model_class", (LogisticProbabilityModel, NearestNeighborScenarioModel, RidgeReturnModel))
def test_experimental_models_return_standardized_distribution(model_class):
    features = _features(); model = model_class(horizon_sessions=20); model.fit(features); result = model.predict(features)
    assert result.expected_return is not None
    assert 0 <= result.probability_positive_return <= 1
    assert result.lower_price <= result.median_price <= result.upper_price


def test_historical_baseline_requires_fit():
    with pytest.raises(RuntimeError): HistoricalBaseline().predict(_features())


def test_registry_keeps_active_and_experimental_models_distinct():
    registrations = build_models(("historical_baseline",), ("logistic_probability", "nearest_neighbor_scenarios", "ridge_return"))
    assert [registration.status for registration in registrations] == ["active", "experimental", "experimental", "experimental"]