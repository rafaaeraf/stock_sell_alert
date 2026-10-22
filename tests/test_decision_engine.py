from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

from cdns_advisor.market_state import MarketSession, MarketState
from cdns_advisor.models.base import PredictionResult
from cdns_advisor.strategy.decision_engine import RecommendationState, decide

NY = ZoneInfo("America/New_York")


def _session(state):
    now = datetime(2026, 10, 21, 11, tzinfo=NY)
    return MarketSession(state, now, now, now, False)


def _prediction(expected, probability):
    return PredictionResult("historical_baseline", "1", 100, datetime(2026, 10, 20, tzinfo=NY), 20, expected, probability, 90, 100, 110)


def _features(distance=-0.01):
    return pd.DataFrame({"distance_from_high_20_pct": [distance], "Close": [100]})


def test_regular_session_sells_only_with_two_signals():
    result = decide(_session(MarketState.REGULAR), 101, datetime(2026, 10, 21, tzinfo=NY), (_prediction(-0.01, 0.4),), _features())
    assert result.state == RecommendationState.SELL_NOW


def test_outside_regular_session_prepares_for_open():
    result = decide(_session(MarketState.AFTER_HOURS), 101, datetime(2026, 10, 21, tzinfo=NY), (_prediction(-0.01, 0.4),), _features())
    assert result.state == RecommendationState.PREPARE_FOR_OPEN


def test_strong_upside_waits():
    result = decide(_session(MarketState.REGULAR), 101, datetime(2026, 10, 21, tzinfo=NY), (_prediction(0.04, 0.65),), _features(-0.10))
    assert result.state == RecommendationState.WAIT


def test_missing_reference_fails_safe():
    result = decide(_session(MarketState.REGULAR), None, None, (_prediction(0.01, 0.5),), _features())
    assert result.state == RecommendationState.INSUFFICIENT_DATA