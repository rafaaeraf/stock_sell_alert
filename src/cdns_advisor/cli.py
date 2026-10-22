"""Command-line workflows for validated data collection and exploratory analysis."""

import argparse
import logging
import time
from pathlib import Path

from cdns_advisor.config import load_data_settings
from cdns_advisor.data.validation import validate_daily_prices
from cdns_advisor.data.yfinance_provider import YFinanceProvider
from cdns_advisor.features.market_context import add_market_context
from cdns_advisor.features.technical import calculate_technical_features
from cdns_advisor.reports.console import render_exploratory_report

LOGGER = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(prog="cdns_advisor", description="CDNS Monthly Sell Advisor")
    parser.add_argument("command", choices=("data", "analyze"), help="Run a project workflow.")
    parser.add_argument("--config", type=Path, default=Path("config.yaml"), help="YAML configuration path.")
    parser.add_argument("--debug", action="store_true", help="Show diagnostic logging.")
    args = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.debug else logging.INFO, format="%(levelname)s %(message)s")
    if args.command == "data":
        run_data_summary(args.config)
    else:
        run_exploratory_analysis(args.config)


def _collect_validated_data(config_path: Path):
    settings = load_data_settings(config_path)
    provider = YFinanceProvider()
    print(f"1. Initialization and configuration ({config_path}) ... OK")
    print("2. Market-state detection ... skipped (daily-history workflow)")
    symbols = (settings.primary_symbol, *settings.benchmark_symbols)
    print(f"3. Data collection ({provider.name}; {', '.join(symbols)}) ...")
    collected = {}
    failures = 0
    for symbol in symbols:
        try:
            data = provider.fetch_daily_prices(symbol, settings.history_period)
            result = validate_daily_prices(data, max_age_days=settings.max_daily_data_age_days)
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


def run_data_summary(config_path: Path = Path("config.yaml")) -> None:
    started = time.perf_counter()
    _collect_validated_data(config_path)
    print(f"5. Data summary ... completed in {time.perf_counter() - started:.2f}s")


def run_exploratory_analysis(config_path: Path = Path("config.yaml")) -> None:
    started = time.perf_counter()
    settings, data = _collect_validated_data(config_path)
    print("5. Feature calculation ...")
    features = calculate_technical_features(data[settings.primary_symbol].prices)
    benchmarks = {symbol: data[symbol].prices for symbol in settings.benchmark_symbols}
    features = add_market_context(features, benchmarks)
    render_exploratory_report(features, settings.primary_symbol)
    print(f"7. Report generation ... completed in {time.perf_counter() - started:.2f}s")


def _print_result(data, result) -> None:
    print(f"  {data.symbol}: {result.row_count} rows; {result.first_observation} to {result.last_observation}")
    print(f"    source={data.provider_name}; retrieved={data.retrieved_at.isoformat()}; basis={data.price_basis}")
    for warning in result.warnings:
        print(f"    WARNING: {warning}")
    for error in result.errors:
        print(f"    ERROR: {error}")