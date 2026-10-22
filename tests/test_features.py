import pandas as pd
import pytest

from cdns_advisor.features.market_context import add_market_context
from cdns_advisor.features.technical import calculate_technical_features


def _prices(length: int = 250) -> pd.DataFrame:
    index = pd.date_range("2025-01-01", periods=length, freq="B", tz="America/New_York")
    close = pd.Series(range(100, 100 + length), index=index, dtype=float)
    return pd.DataFrame({"Open": close - 0.5, "High": close + 1, "Low": close - 1, "Close": close, "Volume": 1_000_000}, index=index)


def test_technical_features_include_expected_indicators():
    result = calculate_technical_features(_prices())
    expected = {"sma_20", "sma_50", "sma_200", "rsi_14", "macd", "atr_14", "bollinger_upper_20", "relative_volume_20", "return_20d", "volatility_20d_annualized"}
    assert expected.issubset(result.columns)
    assert result["sma_20"].iloc[-1] == 339.5
    assert result["return_20d"].iloc[-1] == pytest.approx(20 / 329)


def test_features_are_not_changed_by_future_rows():
    prices = _prices()
    cutoff = prices.index[100]
    full = calculate_technical_features(prices)
    truncated = calculate_technical_features(prices.loc[:cutoff])
    pd.testing.assert_series_equal(full.loc[cutoff, truncated.columns], truncated.loc[cutoff])


def test_market_context_adds_relative_return_without_filling_missing_dates():
    primary = calculate_technical_features(_prices(40))
    benchmark = _prices(40)
    result = add_market_context(primary, {"^GSPC": benchmark})
    assert "relative_return_vs_gspc_20d" in result
    assert result["relative_return_vs_gspc_20d"].iloc[-1] == 0