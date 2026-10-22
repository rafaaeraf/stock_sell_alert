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
class AppSettings:
    data: DataSettings
    models: ModelSettings


def load_settings(path: Path = Path("config.yaml")) -> AppSettings:
    if not path.exists():
        return AppSettings(DataSettings(), ModelSettings())
    with path.open(encoding="utf-8") as config_file:
        config = yaml.safe_load(config_file) or {}
    symbols = config.get("symbols", {})
    data = config.get("data", {})
    models = config.get("models", {})
    return AppSettings(
        data=DataSettings(
            primary_symbol=symbols.get("primary", "CDNS"),
            benchmark_symbols=tuple(symbols.get("benchmarks", ("^GSPC", "SOXX"))),
            history_period=config.get("history_period", "5y"),
            max_daily_data_age_days=data.get("max_daily_data_age_days", 7),
        ),
        models=ModelSettings(
            horizon_sessions=models.get("horizon_sessions", 20),
            active=tuple(models.get("active", ("historical_baseline",))),
            experimental=tuple(models.get("experimental", ("logistic_probability",))),
        ),
    )


def load_data_settings(path: Path = Path("config.yaml")) -> DataSettings:
    """Backward-compatible access to the data subset of application settings."""
    return load_settings(path).data