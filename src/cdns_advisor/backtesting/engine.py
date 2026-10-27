"""Walk-forward simulation with a strict separation of decision-time and outcome data."""

from dataclasses import dataclass

import pandas as pd

from cdns_advisor.backtesting.baselines import sell_at_horizon, sell_at_threshold_or_horizon, sell_immediately, sell_on_day_10
from cdns_advisor.market_state import MarketSession, MarketState
from cdns_advisor.strategy.contracts import DecisionContext, as_decision_input
from cdns_advisor.strategy.decision_engine import RecommendationState, decide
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

def calendar_month_cycles(features: pd.DataFrame, config: BacktestConfig) -> list[dict]:
    """Build non-overlapping complete calendar-month sale obligations.

    The final observed month is excluded because daily data cannot establish that it
    is complete. The first eligible cycle starts only after sufficient feature/model
    history exists.
    """
    periods = pd.Series(features.index.tz_localize(None).to_period("M"), index=features.index)
    cycles = []
    for month, rows in periods.groupby(periods):
        positions = [features.index.get_loc(timestamp) for timestamp in rows.index]
        if positions[0] < config.minimum_history_sessions:
            continue
        cycles.append({"month": str(month), "start": positions[0], "end": positions[-1]})
    return cycles[:-1]


def chronological_month_segments(cycles: list[dict], config: BacktestConfig) -> dict[str, list[dict]]:
    validation_start = int(len(cycles) * (1 - config.validation_fraction - config.test_fraction))
    test_start = int(len(cycles) * (1 - config.test_fraction))
    return {"train": cycles[:validation_start], "validation": cycles[validation_start:test_start], "test": cycles[test_start:]}


def run_calendar_month_backtest(features: pd.DataFrame, config: BacktestConfig, active_models: tuple[str, ...], experimental_models: tuple[str, ...], segment: str = "test") -> pd.DataFrame:
    """Backtest one compulsory sale per non-overlapping calendar month.

    Each model is evaluated daily within a month using point-in-time data. It may
    sell when its own rule says so, but is forced to sell at month-end if it never
    does. Thus every strategy completes exactly one sale per evaluated month.
    """
    if segment not in {"train", "validation", "test", "all"}:
        raise ValueError("segment must be train, validation, test, or all.")
    segments = chronological_month_segments(calendar_month_cycles(features, config), config)
    selected = ("train", "validation", "test") if segment == "all" else (segment,)
    rows = []
    for evaluation_segment in selected:
        for cycle in segments[evaluation_segment]:
            monthly_prices = features.iloc[cycle["start"] : cycle["end"] + 1]
            timestamp = monthly_prices.index[0]
            available = features.iloc[: cycle["start"] + 1]
            context = {"evaluation_segment": evaluation_segment, "decision_year": timestamp.year, "market_regime": _market_regime(available, config.regime_threshold), "cycle_month": cycle["month"]}
            choices = (sell_immediately(monthly_prices), sell_on_day_10(monthly_prices), _month_end_choice(monthly_prices), sell_at_threshold_or_horizon(monthly_prices, config.threshold_return))
            rows.extend(_score_choice(timestamp, monthly_prices, choice.offset, choice.strategy, None, context) for choice in choices)
            for registration in build_models(active_models, experimental_models, config.horizon_sessions):
                rows.append(_simulate_monthly_model(features, cycle, registration, timestamp, monthly_prices, context))
    return pd.DataFrame(rows)


def _month_end_choice(monthly_prices: pd.DataFrame):
    from cdns_advisor.backtesting.baselines import SaleChoice
    return SaleChoice(len(monthly_prices) - 1, "sell_at_month_end")


def _simulate_monthly_model(features, cycle, registration, cycle_start, monthly_prices, context):
    chosen_offset, chosen_probability = len(monthly_prices) - 1, None
    for offset, (_, row) in enumerate(monthly_prices.iterrows()):
        position = cycle["start"] + offset
        available = features.iloc[: position + 1]
        model = registration.model
        try:
            model.fit(available)
            prediction = model.predict(available)
        except (ValueError, RuntimeError):
            continue
        session_time = available.index[-1].to_pydatetime()
        session = MarketSession(MarketState.REGULAR, session_time, session_time, session_time, False)
        distance = row.get("distance_from_high_20_pct")
        decision_context = DecisionContext(session, float(row["Close"]), available.index[-1], (as_decision_input(prediction),), None if pd.isna(distance) else float(distance))
        recommendation = decide(decision_context)
        chosen_probability = prediction.probability_positive_return
        if recommendation.state == RecommendationState.SELL_NOW:
            chosen_offset = offset
            break
    return _score_choice(cycle_start, monthly_prices, chosen_offset, f"{registration.status}:{registration.model.name}", chosen_probability, context)

def run_monthly_sale_simulation(features: pd.DataFrame, config: BacktestConfig, active_models: tuple[str, ...], experimental_models: tuple[str, ...], months: int = 36) -> pd.DataFrame:
    """Replay one compulsory sale per completed calendar month, without future inputs.

    Each individual model, the active-model ensemble, and every baseline receives
    one share per month. Cash proceeds therefore start at zero and accumulate one
    sale price per completed month. ``perfect_close`` is intentionally hindsight
    only: it chooses the highest *closing* price after the month is complete.
    """
    if months < 1:
        raise ValueError("months must be at least 1.")
    cycles = calendar_month_cycles(features, config)[-months:]
    if not cycles:
        return pd.DataFrame()
    registrations = build_models(active_models, experimental_models, config.horizon_sessions)
    rows: list[dict] = []
    for cycle in cycles:
        monthly_prices = features.iloc[cycle["start"] : cycle["end"] + 1]
        cycle_start = monthly_prices.index[0]
        available_at_start = features.iloc[: cycle["start"] + 1]
        context = {
            "evaluation_segment": "simulation",
            "decision_year": cycle_start.year,
            "market_regime": _market_regime(available_at_start, config.regime_threshold),
            "cycle_month": cycle["month"],
        }
        choices = (
            sell_immediately(monthly_prices),
            sell_on_day_10(monthly_prices),
            _month_end_choice(monthly_prices),
            sell_at_threshold_or_horizon(monthly_prices, config.threshold_return),
        )
        for choice in choices:
            rows.append(_simulation_row(cycle_start, monthly_prices, choice.offset, choice.strategy, None, context, "BASELINE", choice.strategy == "sell_at_month_end"))
        perfect_offset = int(monthly_prices["Close"].to_numpy().argmax())
        rows.append(_simulation_row(cycle_start, monthly_prices, perfect_offset, "perfect_close_hindsight", None, context, "HINDSIGHT_ONLY", False))

        unresolved_models = {f"{registration.status}:{registration.model.name}": registration for registration in registrations}
        ensemble_key = "overall:active_ensemble"
        ensemble_open = bool(active_models)
        for offset, (_, row) in enumerate(monthly_prices.iterrows()):
            position = cycle["start"] + offset
            available = features.iloc[: position + 1]
            predictions = {}
            for registration in registrations:
                try:
                    registration.model.fit(available)
                    predictions[registration] = registration.model.predict(available)
                except (ValueError, RuntimeError):
                    continue
            for strategy, registration in tuple(unresolved_models.items()):
                prediction = predictions.get(registration)
                if prediction is None:
                    continue
                recommendation = _daily_recommendation(row, available, (as_decision_input(prediction),))
                if recommendation.state == RecommendationState.SELL_NOW:
                    rows.append(_simulation_row(cycle_start, monthly_prices, offset, strategy, prediction.probability_positive_return, context, recommendation.state.value, False))
                    del unresolved_models[strategy]
            if ensemble_open:
                ensemble_inputs = tuple(as_decision_input(prediction) for registration, prediction in predictions.items() if registration.status == "active")
                recommendation = _daily_recommendation(row, available, ensemble_inputs)
                if recommendation.state == RecommendationState.SELL_NOW:
                    rows.append(_simulation_row(cycle_start, monthly_prices, offset, ensemble_key, None, context, recommendation.state.value, False))
                    ensemble_open = False

        last_offset = len(monthly_prices) - 1
        for strategy in unresolved_models:
            rows.append(_simulation_row(cycle_start, monthly_prices, last_offset, strategy, None, context, "FORCED_MONTH_END", True))
        if ensemble_open:
            rows.append(_simulation_row(cycle_start, monthly_prices, last_offset, ensemble_key, None, context, "FORCED_MONTH_END", True))

    result = pd.DataFrame(rows).sort_values(["cycle_month", "strategy"]).reset_index(drop=True)
    result["cumulative_sale_proceeds"] = result.groupby("strategy", sort=False)["sale_price"].cumsum()
    return result


def _daily_recommendation(row: pd.Series, available: pd.DataFrame, model_inputs: tuple):
    session_time = available.index[-1].to_pydatetime()
    session = MarketSession(MarketState.REGULAR, session_time, session_time, session_time, False)
    distance = row.get("distance_from_high_20_pct")
    return decide(DecisionContext(session, float(row["Close"]), available.index[-1], model_inputs, None if pd.isna(distance) else float(distance)))


def _simulation_row(cycle_start, monthly_prices: pd.DataFrame, offset: int, strategy: str, probability: float | None, context: dict, decision_state: str, forced_month_end: bool) -> dict:
    row = _score_choice(cycle_start, monthly_prices, offset, strategy, probability, context)
    row.update({
        "sale_timestamp": monthly_prices.index[offset],
        "sale_day_of_month_cycle": offset + 1,
        "decision_state": decision_state,
        "forced_month_end": forced_month_end,
    })
    return row