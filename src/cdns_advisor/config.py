from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class DataSettings:
    primary_symbol: str = "CDNS"
    benchmark_symbols: tuple[str, ...] = ("^GSPC", "SOXX")
    history_period: str = "5y"
    max_daily_data_age_days: int = 7


@dataclass(frozen=True)
class ModelSettings:
    horizon_sessions: int = 20
    active: tuple[str, ...] = ("historical_baseline",)
    experimental: tuple[str, ...] = ("logistic_probability",)


@dataclass(frozen=True)
class BacktestSettings:
    minimum_history_sessions: int = 250
    threshold_return: float = 0.05
    validation_fraction: float = 0.2
    test_fraction: float = 0.2


@dataclass(frozen=True)
class AppSettings:
    data: DataSettings
    models: ModelSettings
    backtest: BacktestSettings


def load_settings(path: Path = Path("config.yaml")) -> AppSettings:
    if not path.exists():
        return AppSettings(DataSettings(), ModelSettings(), BacktestSettings())
    with path.open(encoding="utf-8") as config_file:
        config = yaml.safe_load(config_file) or {}
    symbols, data, models, backtest = (config.get(name, {}) for name in ("symbols", "data", "models", "backtesting"))
    return AppSettings(
        data=DataSettings(symbols.get("primary", "CDNS"), tuple(symbols.get("benchmarks", ("^GSPC", "SOXX"))), config.get("history_period", "5y"), data.get("max_daily_data_age_days", 7)),
        models=ModelSettings(models.get("horizon_sessions", 20), tuple(models.get("active", ("historical_baseline",))), tuple(models.get("experimental", ("logistic_probability",)))),
        backtest=BacktestSettings(backtest.get("minimum_history_sessions", 250), backtest.get("threshold_return", 0.05), backtest.get("validation_fraction", 0.2), backtest.get("test_fraction", 0.2)),
    )


def load_data_settings(path: Path = Path("config.yaml")) -> DataSettings:
    return load_settings(path).data