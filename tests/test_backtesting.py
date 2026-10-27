import pandas as pd

from cdns_advisor.backtesting.engine import BacktestConfig, calendar_month_cycles, chronological_segments, run_calendar_month_backtest, run_monthly_sale_simulation, run_walk_forward_backtest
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

def test_calendar_month_backtest_has_one_sale_per_complete_month():
    features = _features(520)
    config = BacktestConfig(minimum_history_sessions=250, horizon_sessions=20)
    cycles = calendar_month_cycles(features, config)
    results = run_calendar_month_backtest(features, config, ("historical_baseline",), (), "all")
    immediate = results[results["strategy"] == "sell_immediately"]
    assert len(immediate) == len(cycles)
    assert immediate["cycle_month"].is_unique
    assert immediate["sessions_to_sale"].eq(0).all()
    month_end = results[results["strategy"] == "sell_at_month_end"]
    assert len(month_end) == len(cycles)
    assert (month_end["sessions_to_sale"] > 0).all()


def test_calendar_month_excludes_final_incomplete_month():
    features = _features(360)
    cycles = calendar_month_cycles(features, BacktestConfig(minimum_history_sessions=250))
    assert cycles[-1]["month"] != str(features.index[-1].tz_localize(None).to_period("M"))

def test_monthly_simulation_has_one_sale_and_hindsight_best_close_per_month():
    features = _features(520)
    config = BacktestConfig(minimum_history_sessions=250, horizon_sessions=20)
    results = run_monthly_sale_simulation(features, config, ("historical_baseline",), (), months=3)
    expected = {"active:historical_baseline", "overall:active_ensemble", "sell_immediately", "sell_on_day_10", "sell_at_month_end", "threshold_or_horizon", "perfect_close_hindsight"}
    assert expected.issubset(set(results["strategy"]))
    assert results.groupby("strategy")["cycle_month"].nunique().eq(3).all()
    perfect = results[results["strategy"] == "perfect_close_hindsight"]
    for _, row in perfect.iterrows():
        month = features.loc[features.index.tz_localize(None).to_period("M") == pd.Period(row["cycle_month"]), "Close"]
        assert row["sale_price"] == month.max()
    ending_cash = results.groupby("strategy")["cumulative_sale_proceeds"].max()
    assert ending_cash.equals(results.groupby("strategy")["sale_price"].sum())

def test_monthly_simulation_first_month_is_unchanged_by_later_prices():
    features = _features(520)
    config = BacktestConfig(minimum_history_sessions=250, horizon_sessions=20)
    original = run_monthly_sale_simulation(features, config, ("historical_baseline",), (), months=3)
    first_month = original["cycle_month"].min()
    first_month_end = features.index[features.index.tz_localize(None).to_period("M") == pd.Period(first_month)][-1]
    changed = features.copy()
    changed.loc[changed.index > first_month_end, "Close"] *= 10
    repeated = run_monthly_sale_simulation(changed, config, ("historical_baseline",), (), months=3)
    pd.testing.assert_frame_equal(
        original[original["cycle_month"] == first_month].reset_index(drop=True),
        repeated[repeated["cycle_month"] == first_month].reset_index(drop=True),
    )