"""Command-line workflows for validated data, analysis, models, and backtesting."""

import argparse
import logging
import time
from pathlib import Path

from cdns_advisor.backtesting.engine import BacktestConfig, run_walk_forward_backtest
from cdns_advisor.config import load_settings
from cdns_advisor.data.validation import validate_daily_prices
from cdns_advisor.data.yfinance_provider import YFinanceProvider
from cdns_advisor.features.market_context import add_market_context
from cdns_advisor.features.technical import calculate_technical_features
from cdns_advisor.models.registry import build_models
from cdns_advisor.reports.backtesting import render_backtest_report
from cdns_advisor.reports.console import render_exploratory_report
from cdns_advisor.reports.models import render_model_results

LOGGER = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(prog="cdns_advisor", description="CDNS Monthly Sell Advisor")
    parser.add_argument("command", choices=("data", "analyze", "models", "backtest"), help="Run a project workflow.")
    parser.add_argument("--config", type=Path, default=Path("config.yaml"), help="YAML configuration path.")
    parser.add_argument("--segment", choices=("train", "validation", "test", "all"), default="test", help="Chronological backtest segment; used by backtest.")
    parser.add_argument("--debug", action="store_true", help="Show diagnostic logging.")
    args = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.debug else logging.INFO, format="%(levelname)s %(message)s")
    if args.command == "data":
        run_data_summary(args.config)
    elif args.command == "analyze":
        run_exploratory_analysis(args.config)
    elif args.command == "models":
        run_model_diagnostics(args.config)
    else:
        run_backtest(args.config, args.segment)


def _collect_validated_data(config_path: Path):
    settings = load_settings(config_path)
    provider = YFinanceProvider()
    print(f"1. Initialization and configuration ({config_path}) ... OK")
    print("2. Market-state detection ... skipped (daily-history workflow)")
    data_settings = settings.data
    symbols = (data_settings.primary_symbol, *data_settings.benchmark_symbols)
    print(f"3. Data collection ({provider.name}; {', '.join(symbols)}) ...")
    collected, failures = {}, 0
    for symbol in symbols:
        try:
            data = provider.fetch_daily_prices(symbol, data_settings.history_period)
            result = validate_daily_prices(data, max_age_days=data_settings.max_daily_data_age_days)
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
    return settings, collected


def _build_features(settings, data):
    primary = settings.data.primary_symbol
    technical = calculate_technical_features(data[primary].prices)
    return add_market_context(technical, {symbol: data[symbol].prices for symbol in settings.data.benchmark_symbols})


def run_data_summary(config_path: Path = Path("config.yaml")) -> None:
    started = time.perf_counter(); _collect_validated_data(config_path)
    print(f"5. Data summary ... completed in {time.perf_counter() - started:.2f}s")


def run_exploratory_analysis(config_path: Path = Path("config.yaml")) -> None:
    started = time.perf_counter(); settings, data = _collect_validated_data(config_path)
    print("5. Feature calculation ..."); render_exploratory_report(_build_features(settings, data), settings.data.primary_symbol)
    print(f"7. Report generation ... completed in {time.perf_counter() - started:.2f}s")


def run_model_diagnostics(config_path: Path = Path("config.yaml")) -> None:
    started = time.perf_counter(); settings, data = _collect_validated_data(config_path)
    print("5. Feature calculation ...")
    registrations = build_models(settings.models.active, settings.models.experimental, settings.models.horizon_sessions)
    render_model_results(registrations, _build_features(settings, data))
    print(f"7. Model diagnostic report ... completed in {time.perf_counter() - started:.2f}s")


def run_backtest(config_path: Path = Path("config.yaml"), segment: str = "test") -> None:
    started = time.perf_counter(); settings, data = _collect_validated_data(config_path)
    print("5. Feature calculation ...")
    config = BacktestConfig(settings.models.horizon_sessions, settings.backtest.minimum_history_sessions, settings.backtest.threshold_return, settings.backtest.validation_fraction, settings.backtest.test_fraction)
    results = run_walk_forward_backtest(_build_features(settings, data), config, settings.models.active, settings.models.experimental, segment)
    render_backtest_report(results, segment, config.horizon_sessions)
    print(f"7. Backtest completed in {time.perf_counter() - started:.2f}s")


def _print_result(data, result) -> None:
    print(f"  {data.symbol}: {result.row_count} rows; {result.first_observation} to {result.last_observation}")
    print(f"    source={data.provider_name}; retrieved={data.retrieved_at.isoformat()}; basis={data.price_basis}")
    for warning in result.warnings: print(f"    WARNING: {warning}")
    for error in result.errors: print(f"    ERROR: {error}")