import pandas as pd

from cdns_advisor.backtesting.engine import BacktestConfig, chronological_segments, run_walk_forward_backtest
from cdns_advisor.backtesting.metrics import summarize_results
from cdns_advisor.features.market_context import add_market_context
from cdns_advisor.features.technical import calculate_technical_features


def _features(length: int = 360) -> pd.DataFrame:
    index = pd.date_range("2023-01-01", periods=length, freq="B", tz="America/New_York")
    close = pd.Series([100 + day * 0.15 + (day % 11 - 5) for day in range(length)], index=index, dtype=float)
    prices = pd.DataFrame({"Open": close - 0.2, "High": close + 1, "Low": close - 1, "Close": close, "Volume": 1_000_000}, index=index)
    return add_market_context(calculate_technical_features(prices), {"^GSPC": prices * 0.9, "SOXX": prices * 1.1})


def test_segments_are_chronological_and_non_overlapping():
    segments = chronological_segments(_features(), BacktestConfig(minimum_history_sessions=250, horizon_sessions=20))
    assert segments["train"].max() < segments["validation"].min() < segments["test"].min()


def test_walk_forward_includes_day_10_baseline_and_context():
    results = run_walk_forward_backtest(_features(), BacktestConfig(minimum_history_sessions=250, horizon_sessions=20), ("historical_baseline",), (), "test")
    assert {"sell_immediately", "sell_on_day_10", "sell_at_horizon", "threshold_or_horizon", "active:historical_baseline"}.issubset(set(results["strategy"]))
    assert {"regret", "upside_capture", "adverse_drawdown", "sessions_to_sale", "decision_year", "market_regime"}.issubset(results.columns)
    assert set(results["market_regime"]).issubset({"up", "down", "flat"})
    assert not summarize_results(results, ("market_regime", "strategy")).empty


def test_drawdown_only_measures_until_strategy_sale():
    features = _features()
    results = run_walk_forward_backtest(features, BacktestConfig(minimum_history_sessions=250, horizon_sessions=20), (), (), "test")
    immediate = results[results["strategy"] == "sell_immediately"]
    assert (immediate["adverse_drawdown"] <= 0).all()
    assert (immediate["adverse_drawdown"] > -0.02).all()
    assert (results[results["strategy"] == "sell_at_horizon"]["adverse_drawdown"] <= immediate["adverse_drawdown"].to_numpy()).all()


def test_future_changes_do_not_change_first_walk_forward_decision():
    features = _features()
    config = BacktestConfig(minimum_history_sessions=250, horizon_sessions=20, validation_fraction=0, test_fraction=1)
    original = run_walk_forward_backtest(features, config, ("historical_baseline",), (), "test")
    changed = features.copy(); changed.iloc[300:, changed.columns.get_loc("Close")] *= 10
    repeated = run_walk_forward_backtest(changed, config, ("historical_baseline",), (), "test")
    first_date = original["decision_timestamp"].min()
    pd.testing.assert_frame_equal(original[original["decision_timestamp"] == first_date].reset_index(drop=True), repeated[repeated["decision_timestamp"] == first_date].reset_index(drop=True))