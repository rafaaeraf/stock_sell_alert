from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime

import pandas as pd


@dataclass(frozen=True)
class PriceData:
    symbol: str
    prices: pd.DataFrame
    provider_name: str
    retrieved_at: datetime
    price_basis: str
    warnings: tuple[str, ...] = field(default_factory=tuple)


class MarketDataProvider(ABC):
    name: str

    @abstractmethod
    def fetch_daily_prices(self, symbol: str, period: str) -> PriceData:
        """Return daily OHLCV observations with provider metadata."""
