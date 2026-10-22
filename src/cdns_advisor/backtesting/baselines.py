"""Simple, clearly defined strategies used as research comparators."""

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class SaleChoice:
    offset: int
    strategy: str


def sell_immediately(future: pd.DataFrame) -> SaleChoice:
    return SaleChoice(0, "sell_immediately")


def sell_on_day_10(future: pd.DataFrame) -> SaleChoice:
    """Sell ten completed trading sessions after the decision session."""
    return SaleChoice(min(10, len(future) - 1), "sell_on_day_10")


def sell_at_horizon(future: pd.DataFrame) -> SaleChoice:
    return SaleChoice(len(future) - 1, "sell_at_horizon")


def sell_at_threshold_or_horizon(future: pd.DataFrame, target_return: float) -> SaleChoice:
    reference = float(future["Close"].iloc[0])
    matching = future["Close"].ge(reference * (1 + target_return)).to_numpy().nonzero()[0]
    return SaleChoice(int(matching[0]) if len(matching) else len(future) - 1, "threshold_or_horizon")