"""Walk-forward simulation with a strict separation of decision-time and outcome data."""

from dataclasses import dataclass

import pandas as pd

from cdns_advisor.backtesting.baselines import sell_at_horizon, sell_at_threshold_or_horizon, sell_immediately, sell_on_day_10
from cdns_advisor.models.registry import build_models


@dataclass(frozen=True)
class BacktestConfig:
    horizon_sessions: int = 20
    minimum_history_sessions: int = 250
    threshold_return: float = 0.05
    validation_fraction: float = 0.2
    test_fraction: float = 0.2
    regime_threshold: float = 0.02


def chronological_segments(features: pd.DataFrame, config: BacktestConfig) -> dict[str, pd.DatetimeIndex]:
    eligible = features.index[config.minimum_history_sessions : len(features) - config.horizon_sessions]
    validation_start = int(len(eligible) * (1 - config.validation_fraction - config.test_fraction))
    test_start = int(len(eligible) * (1 - config.test_fraction))
    return {"train": eligible[:validation_start], "validation": eligible[validation_start:test_start], "test": eligible[test_start:]}


def run_walk_forward_backtest(features: pd.DataFrame, config: BacktestConfig, active_models: tuple[str, ...], experimental_models: tuple[str, ...], segment: str = "test") -> pd.DataFrame:
    """Refit at each date on prior data; use later data exclusively to score results."""
    if segment not in {"train", "validation", "test", "all"}:
        raise ValueError("segment must be train, validation, test, or all.")
    segments = chronological_segments(features, config)
    selected = ("train", "validation", "test") if segment == "all" else (segment,)
    timestamp_segments = {timestamp: name for name in selected for timestamp in segments[name]}
    positions = {timestamp: position for position, timestamp in enumerate(features.index)}
    rows: list[dict] = []
    for timestamp, evaluation_segment in timestamp_segments.items():
        position = positions[timestamp]
        available, future = features.iloc[: position + 1], features.iloc[position : position + config.horizon_sessions + 1]
        if len(future) != config.horizon_sessions + 1:
            continue
        context = {"evaluation_segment": evaluation_segment, "decision_year": timestamp.year, "market_regime": _market_regime(available, config.regime_threshold)}
        rows.extend(_score_baselines(timestamp, future, config.threshold_return, context))
        for registration in build_models(active_models, experimental_models, config.horizon_sessions):
            model = registration.model
            try:
                model.fit(available)
                prediction = model.predict(available)
            except (ValueError, RuntimeError):
                continue
            probability = prediction.probability_positive_return
            choice = sell_at_horizon(future) if probability is not None and probability >= 0.5 else sell_immediately(future)
            rows.append(_score_choice(timestamp, future, choice.offset, f"{registration.status}:{model.name}", probability, context))
    return pd.DataFrame(rows)


def _market_regime(available: pd.DataFrame, threshold: float) -> str:
    value = available["benchmark_gspc_return_20d"].iloc[-1]
    if pd.isna(value) or abs(value) < threshold:
        return "flat"
    return "up" if value > 0 else "down"


def _score_baselines(timestamp, future: pd.DataFrame, threshold_return: float, context: dict) -> list[dict]:
    choices = (sell_immediately(future), sell_on_day_10(future), sell_at_horizon(future), sell_at_threshold_or_horizon(future, threshold_return))
    return [_score_choice(timestamp, future, choice.offset, choice.strategy, None, context) for choice in choices]


def _score_choice(timestamp, future: pd.DataFrame, offset: int, strategy: str, probability: float | None, context: dict) -> dict:
    reference = float(future["Close"].iloc[0])
    sale_price = float(future["Close"].iloc[offset])
    full_horizon = future.iloc[: offset + 1]
    realized_max = float(future["High"].max())
    realized_min_while_waiting = float(full_horizon["Low"].min())
    sale_return = sale_price / reference - 1
    available_upside = max(realized_max / reference - 1, 0.0)
    upside_capture = max(sale_return, 0.0) / available_upside if available_upside else float(sale_return >= 0.0)
    return {
        "decision_timestamp": timestamp, "strategy": strategy, "reference_price": reference, "sale_price": sale_price,
        "sale_return": sale_return, "realized_max": realized_max, "regret": realized_max / reference - 1 - sale_return,
        "upside_capture": upside_capture, "wait_beats_immediate": sale_return > 0.0,
        "adverse_drawdown": realized_min_while_waiting / reference - 1, "sessions_to_sale": offset,
        "model_probability_positive_return": probability, **context,
    }