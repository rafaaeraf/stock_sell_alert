"""Precisely defined per-decision and aggregate backtest metrics."""

import pandas as pd


METRIC_AGGREGATIONS = {
    "observations": ("strategy", "size"),
    "average_return": ("sale_return", "mean"),
    "median_return": ("sale_return", "median"),
    "average_regret": ("regret", "mean"),
    "average_upside_capture": ("upside_capture", "mean"),
    "wait_beats_immediate_rate": ("wait_beats_immediate", "mean"),
    "average_adverse_drawdown": ("adverse_drawdown", "mean"),
    "average_sessions_to_sale": ("sessions_to_sale", "mean"),
}


def summarize_results(results: pd.DataFrame, group_columns: tuple[str, ...] = ("strategy",)) -> pd.DataFrame:
    """Aggregate outcomes while retaining each group sample size."""
    return results.groupby(list(group_columns), sort=True).agg(**METRIC_AGGREGATIONS).reset_index()