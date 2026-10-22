from datetime import datetime
from zoneinfo import ZoneInfo

from cdns_advisor.market_state import MarketSession, MarketState
from cdns_advisor.strategy.contracts import DecisionContext, ModelDecisionInput
from cdns_advisor.strategy.decision_engine import RecommendationState, decide

NY = ZoneInfo("America/New_York")


def _session(state):
    now = datetime(2026, 10, 21, 11, tzinfo=NY)
    return MarketSession(state, now, now, now, False)


def _input(name, expected, probability):
    return ModelDecisionInput(name, 20, expected, probability)


def _context(state=MarketState.REGULAR, signals=(), distance=-0.01, price=101):
    return DecisionContext(_session(state), price, datetime(2026, 10, 21, tzinfo=NY), tuple(signals), distance)


def test_regular_session_sells_with_model_evidence_and_near_high():
    result = decide(_context(signals=(_input("any_new_model", -0.01, 0.4),)))
    assert result.state == RecommendationState.SELL_NOW


def test_outside_regular_session_prepares_for_open():
    result = decide(_context(MarketState.AFTER_HOURS, (_input("different_model", -0.01, 0.4),)))
    assert result.state == RecommendationState.PREPARE_FOR_OPEN


def test_multiple_models_can_reach_sell_threshold_without_near_high():
    result = decide(_context(signals=(_input("model_a", -0.01, 0.5), _input("model_b", 0.01, 0.4)), distance=-0.10))
    assert result.state == RecommendationState.SELL_NOW


def test_conflicting_ensemble_waits():
    result = decide(_context(signals=(_input("weak_model", -0.01, 0.4), _input("strong_model", 0.04, 0.65))))
    assert result.state == RecommendationState.WAIT


def test_missing_reference_fails_safe():
    result = decide(_context(signals=(_input("model", 0.01, 0.5),), price=None))
    assert result.state == RecommendationState.INSUFFICIENT_DATA