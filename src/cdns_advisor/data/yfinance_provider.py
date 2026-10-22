from datetime import UTC, datetime

import pandas as pd

from cdns_advisor.data.base import MarketDataProvider, PriceData

REQUIRED_DAILY_COLUMNS = ["Open", "High", "Low", "Close", "Volume"]


class YFinanceProvider(MarketDataProvider):
    name = "yfinance"

    def fetch_daily_prices(self, symbol: str, period: str) -> PriceData:
        history = self._history(symbol, period=period, interval="1d", prepost=False)
        warnings: tuple[str, ...] = ()
        if not history.empty and set(REQUIRED_DAILY_COLUMNS).issubset(history.columns):
            incomplete = history[REQUIRED_DAILY_COLUMNS].isna().any(axis=1)
            if incomplete.iloc[-1]:
                history = history.iloc[:-1]
                warnings = ("Dropped trailing incomplete daily observation; it is not treated as an official close.",)
        return PriceData(symbol, history, self.name, datetime.now(UTC), "unadjusted OHLC; provider-supplied Adj Close retained when available", warnings)

    def fetch_intraday_prices(self, symbol: str, period: str = "1d", interval: str = "1m") -> PriceData:
        """Request provider-supplied intraday/pre-post bars; freshness is checked by caller."""
        history = self._history(symbol, period=period, interval=interval, prepost=True)
        return PriceData(symbol, history, self.name, datetime.now(UTC), "unadjusted provider-supplied intraday/pre-post OHLCV", ("Intraday data may be delayed; provider delay is unknown and is not presented as real-time.",))

    def _history(self, symbol: str, *, period: str, interval: str, prepost: bool) -> pd.DataFrame:
        try:
            import yfinance as yf
        except ImportError as error:
            raise RuntimeError("yfinance is not installed. Run: python -m pip install -e .[dev]") from error
        history = yf.Ticker(symbol).history(period=period, interval=interval, auto_adjust=False, prepost=prepost)
        if isinstance(history.columns, pd.MultiIndex):
            history.columns = history.columns.get_level_values(0)
        return history