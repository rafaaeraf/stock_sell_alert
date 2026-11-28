"""Command-line workflows for validated data, analysis, models, backtests, and advice."""

import argparse
from contextlib import redirect_stdout
from io import StringIO
import logging
import time
from pathlib import Path

import pandas as pd

from cdns_advisor.backtesting.engine import BacktestConfig, run_calendar_month_backtest, run_monthly_sale_simulation, run_walk_forward_backtest
from cdns_advisor.config import load_settings
from cdns_advisor.data.validation import validate_daily_prices
from cdns_advisor.data.yfinance_provider import YFinanceProvider
from cdns_advisor.features.market_context import add_market_context
from cdns_advisor.features.technical import calculate_technical_features
from cdns_advisor.market_state import MarketState, detect_market_state
from cdns_advisor.models.registry import build_models
from cdns_advisor.notifications import DEFAULT_ALWAYS_RECIPIENTS_PATH, DEFAULT_HISTORY_PATH, DEFAULT_SELL_RECIPIENTS_PATH, append_recommendation_history, combine_recipients, notification_decision, read_recipients, read_recommendation_history, send_stdout_email
from cdns_advisor.reports.backtesting import render_backtest_report
from cdns_advisor.reports.simulation import render_simulation_report
from cdns_advisor.reports.console import render_exploratory_report
from cdns_advisor.reports.models import render_model_results
from cdns_advisor.reports.recommendation import render_recommendation
from cdns_advisor.strategy.contracts import DecisionContext, as_decision_input
from cdns_advisor.strategy.decision_engine import decide

LOGGER = logging.getLogger(__name__)
INTRADAY_MAX_AGE_MINUTES = 30


def main() -> None:
    parser = argparse.ArgumentParser(prog="cdns_advisor", description="CDNS Monthly Sell Advisor")
    parser.add_argument("command", choices=("data", "analyze", "models", "backtest", "simulate", "recommend"), help="Run a project workflow.")
    parser.add_argument("--config", type=Path, default=Path("config.yaml"), help="YAML configuration path.")
    parser.add_argument("--segment", choices=("train", "validation", "test", "all"), default="test", help="Chronological backtest segment; used by backtest.")
    parser.add_argument("--backtest-mode", choices=("calendar_month", "rolling"), default="calendar_month", help="Backtest policy; calendar_month enforces one sale each month.")
    parser.add_argument("--simulation-months", type=int, default=36, help="Completed calendar months to replay for simulate (default: 36).")
    parser.add_argument("--notification-mode", choices=("default", "notify", "always"), default="default", help="Email behavior for recommend: default, notify on monthly sale events, or always.")
    parser.add_argument("--history-path", type=Path, default=DEFAULT_HISTORY_PATH, help="Recommendation-history JSONL path (default: current directory).")
    parser.add_argument("--always-recipients-path", type=Path, default=DEFAULT_ALWAYS_RECIPIENTS_PATH, help="Recipients for every notify-mode report.")
    parser.add_argument("--sell-recipients-path", type=Path, default=DEFAULT_SELL_RECIPIENTS_PATH, help="Recipients for monthly sell signals and forced reminders.")
    parser.add_argument("--debug", action="store_true", help="Show diagnostic logging.")
    args = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.debug else logging.INFO, format="%(levelname)s %(message)s")
    if args.command == "data":
        run_data_summary(args.config)
    elif args.command == "analyze":
        run_exploratory_analysis(args.config)
    elif args.command == "models":
        run_model_diagnostics(args.config)
    elif args.command == "backtest":
        run_backtest(args.config, args.segment, args.backtest_mode)
    elif args.command == "simulate":
        run_simulation(args.config, args.simulation_months)
    else:
        run_recommendation_product(args.config, args.notification_mode, args.history_path, args.always_recipients_path, args.sell_recipients_path)


def _collect_validated_data(config_path: Path, show_initialization: bool = True):
    settings, provider = load_settings(config_path), YFinanceProvider()
    if show_initialization:
        print(f"1. Initialization and configuration ({config_path}) ... OK")
    symbols = (settings.data.primary_symbol, *settings.data.benchmark_symbols)
    print(f"3. Data collection ({provider.name}; {', '.join(symbols)}) ...")
    collected, failures = {}, 0
    for symbol in symbols:
        try:
            data = provider.fetch_daily_prices(symbol, settings.data.history_period)
            result = validate_daily_prices(data, max_age_days=settings.data.max_daily_data_age_days)
            _print_result(data, result)
            if result.valid:
                collected[symbol] = data
            else:
                failures += 1
        except Exception as error:
            failures += 1
            LOGGER.error("Data collection failed for %s via %s: %s", symbol, provider.name, error)
    print(f"4. Data validation ... {'FAILED' if failures else 'OK'}")
    if failures:
        raise SystemExit(1)
    return settings, provider, collected


def _build_features(settings, data):
    primary = settings.data.primary_symbol
    technical = calculate_technical_features(data[primary].prices)
    return add_market_context(technical, {symbol: data[symbol].prices for symbol in settings.data.benchmark_symbols})


def run_data_summary(config_path: Path = Path("config.yaml")) -> None:
    started = time.perf_counter()
    _collect_validated_data(config_path)
    print(f"5. Data summary ... completed in {time.perf_counter() - started:.2f}s")


def run_exploratory_analysis(config_path: Path = Path("config.yaml")) -> None:
    started = time.perf_counter()
    settings, _, data = _collect_validated_data(config_path)
    print("5. Feature calculation ...")
    render_exploratory_report(_build_features(settings, data), settings.data.primary_symbol)
    print(f"7. Report generation ... completed in {time.perf_counter() - started:.2f}s")


def run_model_diagnostics(config_path: Path = Path("config.yaml")) -> None:
    started = time.perf_counter()
    settings, _, data = _collect_validated_data(config_path)
    print("5. Feature calculation ...")
    registrations = build_models(settings.models.active, settings.models.experimental, settings.models.horizon_sessions)
    render_model_results(registrations, _build_features(settings, data))
    print(f"7. Model diagnostic report ... completed in {time.perf_counter() - started:.2f}s")


def run_backtest(config_path: Path = Path("config.yaml"), segment: str = "test", mode: str = "calendar_month") -> None:
    started = time.perf_counter()
    settings, _, data = _collect_validated_data(config_path)
    print("5. Feature calculation ...")
    config = BacktestConfig(settings.models.horizon_sessions, settings.backtest.minimum_history_sessions, settings.backtest.threshold_return, settings.backtest.validation_fraction, settings.backtest.test_fraction)
    runner = run_calendar_month_backtest if mode == "calendar_month" else run_walk_forward_backtest
    results = runner(_build_features(settings, data), config, settings.models.active, settings.models.experimental, segment)
    render_backtest_report(results, segment, config.horizon_sessions, mode)
    print(f"7. Backtest completed in {time.perf_counter() - started:.2f}s")



def run_simulation(config_path: Path = Path("config.yaml"), months: int = 36) -> None:
    """Replay one-share monthly sales using historical daily-close recommendations."""
    started = time.perf_counter()
    settings, _, data = _collect_validated_data(config_path)
    print("5. Feature calculation and point-in-time monthly replay ...")
    config = BacktestConfig(settings.models.horizon_sessions, settings.backtest.minimum_history_sessions, settings.backtest.threshold_return, settings.backtest.validation_fraction, settings.backtest.test_fraction)
    results = run_monthly_sale_simulation(_build_features(settings, data), config, settings.models.active, settings.models.experimental, months)
    render_simulation_report(results, months)
    print(f"7. Simulation completed in {time.perf_counter() - started:.2f}s")

def run_recommendation_product(config_path: Path, notification_mode: str, history_path: Path, always_recipients_path: Path, sell_recipients_path: Path) -> None:
    """Run recommendation mode, preserve history, and deliver reports by recipient policy."""
    prior_history = read_recommendation_history(history_path)
    if notification_mode == "default":
        recommendation, session = run_recommendation(config_path)
        append_recommendation_history(history_path, session, recommendation.state)
        print(f"8. Recommendation history recorded at {history_path}")
        return

    captured = StringIO()
    with redirect_stdout(captured):
        recommendation, session = run_recommendation(config_path)
    stdout = captured.getvalue()
    print(stdout, end="")
    append_recommendation_history(history_path, session, recommendation.state)

    always_recipients = read_recipients(always_recipients_path)
    if notification_mode == "always":
        recipients = combine_recipients(always_recipients, read_recipients(sell_recipients_path))
        reason = "always_test"
    else:
        decision = notification_decision(recommendation.state, session, prior_history)
        recipients = combine_recipients(always_recipients, read_recipients(sell_recipients_path) if decision.send else ())
        reason = decision.reason if decision.send else "daily_report"

    subject = f"CDNS Monthly Sell Advisor | {reason} | {recommendation.state} | {session.observed_at.date().isoformat()}"
    sent_to = send_stdout_email(stdout, recipients, subject)
    print(f"8. Recommendation history recorded; email sent to {len(sent_to)} unique recipient(s) ({reason}).")

def run_recommendation(config_path: Path = Path("config.yaml")) -> None:
    started = time.perf_counter()
    print(f"1. Initialization and configuration ({config_path}) ... OK")
    session = detect_market_state()
    print(f"2. Market-state detection ... {session.state}")
    settings, provider, data = _collect_validated_data(config_path, show_initialization=False)
    print("5. Feature calculation and active-model execution ...")
    features = _build_features(settings, data)
    predictions = []
    for registration in build_models(settings.models.active, (), settings.models.horizon_sessions):
        registration.model.fit(features)
        predictions.append(registration.model.predict(features))
    price, timestamp, warnings = _select_reference_price(provider, settings.data.primary_symbol, data[settings.data.primary_symbol].prices, session)
    distance_high = features["distance_from_high_20_pct"].iloc[-1]
    distance_high = float(distance_high) if pd.notna(distance_high) else None
    model_recommendations = []
    for prediction in predictions:
        model_context = DecisionContext(session, price, timestamp, (as_decision_input(prediction),), distance_high, warnings)
        model_recommendations.append((prediction, decide(model_context)))
    context = DecisionContext(session, price, timestamp, tuple(as_decision_input(prediction) for prediction in predictions), distance_high, warnings)
    recommendation = decide(context)
    render_recommendation(recommendation, session, tuple(model_recommendations))
    print(f"7. Recommendation report ... completed in {time.perf_counter() - started:.2f}s")
    return recommendation, session


def _select_reference_price(provider, symbol, daily_prices, session):
    if session.state == MarketState.CLOSED:
        return _official_close_reference(daily_prices, "Market is closed; reference is the latest official daily close.")
    try:
        intraday = provider.fetch_intraday_prices(symbol).prices
    except Exception as error:
        return _after_hours_fallback(daily_prices, session, f"Intraday retrieval failed: {error}")
    if intraday.empty or "Close" not in intraday:
        return _after_hours_fallback(daily_prices, session, "No intraday reference price was returned.")
    timestamp = pd.Timestamp(intraday.index[-1])
    age = pd.Timestamp(session.observed_at) - timestamp
    if age > pd.Timedelta(minutes=INTRADAY_MAX_AGE_MINUTES) or age < pd.Timedelta(minutes=-5):
        return _after_hours_fallback(daily_prices, session, f"Latest intraday observation is not fresh enough ({age}).")
    return float(intraday["Close"].iloc[-1]), timestamp, ("Reference is provider-supplied intraday/pre-post data; provider delay is unknown and it is not labeled real-time.",)


def _after_hours_fallback(daily_prices, session, reason):
    if session.state == MarketState.AFTER_HOURS:
        return _official_close_reference(daily_prices, f"{reason} After-hours fallback uses the latest official daily close; it is not a live after-hours price.")
    return None, None, (f"{reason} No recommendation is issued.",)


def _official_close_reference(daily_prices, warning):
    return float(daily_prices["Close"].iloc[-1]), daily_prices.index[-1], (warning,)
def _print_result(data, result) -> None:
    print(f"  {data.symbol}: {result.row_count} rows; {result.first_observation} to {result.last_observation}")
    print(f"    source={data.provider_name}; retrieved={data.retrieved_at.isoformat()}; basis={data.price_basis}")
    for warning in result.warnings:
        print(f"    WARNING: {warning}")
    for error in result.errors:
        print(f"    ERROR: {error}")