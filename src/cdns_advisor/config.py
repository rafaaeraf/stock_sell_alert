from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class DataSettings:
    primary_symbol: str = "CDNS"
    benchmark_symbols: tuple[str, ...] = ("^GSPC", "SOXX")
    history_period: str = "5y"
    max_daily_data_age_days: int = 7


def load_data_settings(path: Path = Path("config.yaml")) -> DataSettings:
    """Load the small, explicit Milestone 1 configuration."""
    if not path.exists():
        return DataSettings()
    with path.open(encoding="utf-8") as config_file:
        config = yaml.safe_load(config_file) or {}
    symbols = config.get("symbols", {})
    data = config.get("data", {})
    return DataSettings(
        primary_symbol=symbols.get("primary", "CDNS"),
        benchmark_symbols=tuple(symbols.get("benchmarks", ("^GSPC", "SOXX"))),
        history_period=config.get("history_period", "5y"),
        max_daily_data_age_days=data.get("max_daily_data_age_days", 7),
    )
