from datetime import datetime
from zoneinfo import ZoneInfo

from cdns_advisor.market_state import MarketSession, MarketState
from cdns_advisor.models.base import PredictionResult
from cdns_advisor.reports.recommendation import render_recommendation
from cdns_advisor.strategy.contracts import DecisionContext, as_decision_input
from cdns_advisor.strategy.decision_engine import decide

NY = ZoneInfo("America/New_York")


def _prediction(name: str, expected: float, probability: float) -> PredictionResult:
    now = datetime(2026, 11, 24, 11, tzinfo=NY)
    return PredictionResult(name, "1.0", 100, now, 20, expected, probability, 90, 100, 110)


def test_report_explains_conflicting_votes_and_failed_sell_gate(capsys):
    session_time = datetime(2026, 11, 24, 11, tzinfo=NY)
    session = MarketSession(MarketState.REGULAR, session_time, session_time, session_time, False)
    predictions = (_prediction("sell_one", -0.01, 0.44), _prediction("sell_two", -0.02, 0.40), _prediction("wait_one", 0.04, 0.65))
    ensemble_context = DecisionContext(session, 100, session_time, tuple(as_decision_input(item) for item in predictions), -0.05)
    ensemble = decide(ensemble_context)
    standalone = tuple((prediction, decide(DecisionContext(session, 100, session_time, (as_decision_input(prediction),), -0.05))) for prediction in predictions)

    render_recommendation(ensemble, session, standalone)
    output = capsys.readouterr().out

    assert "ACTION: WAIT" in output
    assert "Votes: 2 sell-supporting - 1 wait-supporting = 1 net sell vote(s)." in output
    assert "20-session-high confirmation: NO" in output
    assert "Raw signal: SELL-SUPPORTING | Standalone conservative state: WAIT" in output
    assert "Raw signal: WAIT-SUPPORTING | Standalone conservative state: WAIT" in output