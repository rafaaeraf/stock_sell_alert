"""Command-line entry point for the initial data-pipeline milestone."""

import argparse
import logging
import time
from pathlib import Path

from cdns_advisor.config import load_data_settings
from cdns_advisor.data.validation import validate_daily_prices
from cdns_advisor.data.yfinance_provider import YFinanceProvider

LOGGER = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(prog="cdns_advisor", description="CDNS Monthly Sell Advisor")
    parser.add_argument("command", choices=("data",), help="Run a Milestone 1 workflow.")
    parser.add_argument("--config", type=Path, default=Path("config.yaml"), help="YAML configuration path.")
    parser.add_argument("--debug", action="store_true", help="Show diagnostic logging.")
    args = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.debug else logging.INFO, format="%(levelname)s %(message)s")
    run_data_summary(args.config)


def run_data_summary(config_path: Path = Path("config.yaml")) -> None:
    settings = load_data_settings(config_path)
    provider = YFinanceProvider()
    print(f"1. Initialization and configuration ({config_path}) ... OK")
    print("2. Market-state detection ... skipped (daily-history workflow)")
    started = time.perf_counter()
    symbols = (settings.primary_symbol, *settings.benchmark_symbols)
    print(f"3. Data collection ({provider.name}; {', '.join(symbols)}) ...")
    failures = 0
    for symbol in symbols:
        try:
            data = provider.fetch_daily_prices(symbol, settings.history_period)
            result = validate_daily_prices(data, max_age_days=settings.max_daily_data_age_days)
            _print_result(data, result)
            failures += not result.valid
        except Exception as error:
            failures += 1
            LOGGER.error("Data collection failed for %s via %s: %s", symbol, provider.name, error)
    print(f"4. Data validation ... {'FAILED' if failures else 'OK'}")
    print(f"5. Data summary ... completed in {time.perf_counter() - started:.2f}s")
    if failures:
        raise SystemExit(1)


def _print_result(data, result) -> None:
    print(f"  {data.symbol}: {result.row_count} rows; {result.first_observation} to {result.last_observation}")
    print(f"    source={data.provider_name}; retrieved={data.retrieved_at.isoformat()}; basis={data.price_basis}")
    for warning in result.warnings:
        print(f"    WARNING: {warning}")
    for error in result.errors:
        print(f"    ERROR: {error}")
