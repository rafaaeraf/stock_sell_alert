from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pandas as pd

from cdns_advisor.cli import _select_reference_price
from cdns_advisor.market_state import MarketSession, MarketState

NY = ZoneInfo("America/New_York")


class _Provider:
    def __init__(self, prices):
        self.prices = prices

    def fetch_intraday_prices(self, symbol):
        return SimpleNamespace(prices=self.prices)


def _daily_prices():
    return pd.DataFrame({"Close": [300.0]}, index=pd.DatetimeIndex([datetime(2026, 11, 27, tzinfo=NY)]))


def test_stale_after_hours_quote_falls_back_to_official_close():
    observed = datetime(2026, 11, 27, 15, 30, tzinfo=NY)
    session = MarketSession(MarketState.AFTER_HOURS, observed, datetime(2026, 11, 27, 9, 30, tzinfo=NY), datetime(2026, 11, 27, 13, tzinfo=NY), True)
    intraday = pd.DataFrame({"Close": [301.0]}, index=pd.DatetimeIndex([datetime(2026, 11, 27, 14, tzinfo=NY)]))

    price, timestamp, warnings = _select_reference_price(_Provider(intraday), "CDNS", _daily_prices(), session)

    assert price == 300.0
    assert timestamp == _daily_prices().index[-1]
    assert "After-hours fallback uses the latest official daily close" in warnings[0]


def test_stale_pre_market_quote_still_fails_safe():
    observed = datetime(2026, 11, 27, 8, tzinfo=NY)
    session = MarketSession(MarketState.PRE_MARKET, observed, datetime(2026, 11, 27, 9, 30, tzinfo=NY), datetime(2026, 11, 27, 13, tzinfo=NY), True)
    intraday = pd.DataFrame({"Close": [301.0]}, index=pd.DatetimeIndex([datetime(2026, 11, 27, 6, tzinfo=NY)]))

    price, timestamp, warnings = _select_reference_price(_Provider(intraday), "CDNS", _daily_prices(), session)

    assert price is None
    assert timestamp is None
    assert warnings[0].endswith("No recommendation is issued.")