from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from cdns_advisor.market_state import MarketSession, MarketState
from cdns_advisor.notifications import append_recommendation_history, combine_recipients, notification_decision, read_recipients, read_recommendation_history
from cdns_advisor.strategy.decision_engine import RecommendationState

NEW_YORK = ZoneInfo("America/New_York")


def _session(year: int, month: int, day: int) -> MarketSession:
    observed = datetime(year, month, day, 15, tzinfo=NEW_YORK)
    return MarketSession(MarketState.REGULAR, observed, observed, observed, False)


def test_history_round_trip_and_first_sell_now_notification(tmp_path: Path):
    path = tmp_path / "history.jsonl"
    session = _session(2026, 10, 6)
    assert notification_decision(RecommendationState.SELL_NOW, session, []).send
    append_recommendation_history(path, session, RecommendationState.SELL_NOW)
    history = read_recommendation_history(path)
    assert len(history) == 1
    assert not notification_decision(RecommendationState.SELL_NOW, session, history).send


def test_last_nasdaq_session_forces_monthly_notification_without_prior_sell():
    session = _session(2026, 10, 30)
    decision = notification_decision(RecommendationState.WAIT, session, [])
    assert decision.send
    assert decision.reason == "forced_month_end"


def test_recipient_file_skips_comments_and_blank_lines(tmp_path: Path):
    path = tmp_path / "recipients.txt"
    path.write_text("# primary\nrafaaeraf@gmail.com\n\nsecond@example.com\n", encoding="utf-8")
    assert read_recipients(path) == ("rafaaeraf@gmail.com", "second@example.com")

def test_final_session_before_regular_close_does_not_force_notification():
    observed = datetime(2026, 10, 30, 12, tzinfo=NEW_YORK)
    close = datetime(2026, 10, 30, 16, tzinfo=NEW_YORK)
    session = MarketSession(MarketState.REGULAR, observed, observed, close, False)
    assert not notification_decision(RecommendationState.WAIT, session, []).send

def test_prepare_for_open_notifies_once_and_prevents_later_sell_now_duplicate():
    session = _session(2026, 10, 6)
    decision = notification_decision(RecommendationState.PREPARE_FOR_OPEN, session, [])
    assert decision.send
    assert decision.reason == "first_prepare_for_open"
    history = [{"timestamp": session.observed_at.isoformat(), "recommendation": RecommendationState.PREPARE_FOR_OPEN.value}]
    assert not notification_decision(RecommendationState.SELL_NOW, session, history).send

def test_combine_recipients_deduplicates_overlapping_delivery_lists():
    always = ("rafaaeraf@gmail.com", "daily@example.com")
    sell = ("rafaaeraf@gmail.com", "sell@example.com")
    assert combine_recipients(always, sell) == ("rafaaeraf@gmail.com", "daily@example.com", "sell@example.com")