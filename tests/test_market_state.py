from datetime import datetime
from zoneinfo import ZoneInfo

from cdns_advisor.market_state import MarketState, detect_market_state

NY = ZoneInfo("America/New_York")


def test_regular_session_is_detected_in_new_york_time():
    assert detect_market_state(datetime(2026, 10, 21, 11, 0, tzinfo=NY)).state == MarketState.REGULAR


def test_nasdaq_holiday_is_closed():
    assert detect_market_state(datetime(2026, 12, 25, 11, 0, tzinfo=NY)).state == MarketState.CLOSED


def test_early_close_transitions_to_after_hours():
    session = detect_market_state(datetime(2026, 11, 27, 14, 0, tzinfo=NY))
    assert session.state == MarketState.AFTER_HOURS
    assert session.is_early_close


def test_pre_market_and_after_hours_are_distinguished():
    assert detect_market_state(datetime(2026, 10, 21, 8, 0, tzinfo=NY)).state == MarketState.PRE_MARKET
    assert detect_market_state(datetime(2026, 10, 21, 18, 0, tzinfo=NY)).state == MarketState.AFTER_HOURS