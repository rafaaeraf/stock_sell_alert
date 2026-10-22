"""NASDAQ-session state derived from a holiday and early-close aware calendar."""

from dataclasses import dataclass
from datetime import datetime, time
from enum import StrEnum
from zoneinfo import ZoneInfo

import pandas as pd
import pandas_market_calendars as mcal

NEW_YORK = ZoneInfo("America/New_York")


class MarketState(StrEnum):
    PRE_MARKET = "PRE_MARKET"
    REGULAR = "REGULAR"
    AFTER_HOURS = "AFTER_HOURS"
    CLOSED = "CLOSED"


@dataclass(frozen=True)
class MarketSession:
    state: MarketState
    observed_at: datetime
    regular_open: datetime | None
    regular_close: datetime | None
    is_early_close: bool


def detect_market_state(now: datetime | None = None) -> MarketSession:
    """Classify US equity session using NASDAQ's calendar in America/New_York."""
    observed = (now or datetime.now(NEW_YORK)).astimezone(NEW_YORK)
    calendar = mcal.get_calendar("NASDAQ")
    schedule = calendar.schedule(start_date=observed.date(), end_date=observed.date())
    if schedule.empty:
        return MarketSession(MarketState.CLOSED, observed, None, None, False)
    row = schedule.iloc[0]
    regular_open, regular_close = row["market_open"].to_pydatetime().astimezone(NEW_YORK), row["market_close"].to_pydatetime().astimezone(NEW_YORK)
    early_close = regular_close.timetz().replace(tzinfo=None) < time(16, 0)
    if time(4, 0) <= observed.timetz().replace(tzinfo=None) < regular_open.timetz().replace(tzinfo=None):
        state = MarketState.PRE_MARKET
    elif regular_open <= observed <= regular_close:
        state = MarketState.REGULAR
    elif regular_close < observed and observed.timetz().replace(tzinfo=None) < time(20, 0):
        state = MarketState.AFTER_HOURS
    else:
        state = MarketState.CLOSED
    return MarketSession(state, observed, regular_open, regular_close, early_close)