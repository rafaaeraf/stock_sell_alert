"""Market and sector comparisons aligned on dates without filling missing prices."""

import pandas as pd


def add_market_context(primary: pd.DataFrame, benchmarks: dict[str, pd.DataFrame], window: int = 20) -> pd.DataFrame:
    """Add trailing relative returns using only same-day-or-earlier benchmark closes."""
    result = primary.copy()
    primary_return = result["Close"].pct_change(window, fill_method=None)
    for symbol, benchmark in benchmarks.items():
        column = f"benchmark_{_safe_name(symbol)}_return_{window}d"
        aligned_close = benchmark["Close"].reindex(result.index)
        benchmark_return = aligned_close.pct_change(window, fill_method=None)
        result[column] = benchmark_return
        result[f"relative_return_vs_{_safe_name(symbol)}_{window}d"] = primary_return - benchmark_return
    return result


def _safe_name(symbol: str) -> str:
    return symbol.replace("^", "").replace("-", "_").lower()