"""Local recommendation history and SMTP notification support."""

from __future__ import annotations

import json
import os
import smtplib
from dataclasses import dataclass
from datetime import datetime, timedelta
from email.message import EmailMessage
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas_market_calendars as mcal

from cdns_advisor.market_state import MarketSession
from cdns_advisor.strategy.decision_engine import RecommendationState

NEW_YORK = ZoneInfo("America/New_York")
DEFAULT_HISTORY_PATH = Path("recommendation_history.jsonl")
DEFAULT_ALWAYS_RECIPIENTS_PATH = Path("recipients_always.txt")
DEFAULT_SELL_RECIPIENTS_PATH = Path("recipients_sell.txt")

SALE_SIGNAL_STATES = frozenset((RecommendationState.SELL_NOW, RecommendationState.PREPARE_FOR_OPEN))


@dataclass(frozen=True)
class NotificationDecision:
    send: bool
    reason: str | None = None


def append_recommendation_history(path: Path, session: MarketSession, state: RecommendationState) -> None:
    """Append one durable, auditable record for every completed recommendation run."""
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {"timestamp": session.observed_at.astimezone(NEW_YORK).isoformat(), "recommendation": state.value}
    with path.open("a", encoding="utf-8") as output:
        output.write(json.dumps(record, sort_keys=True) + "\n")


def read_recommendation_history(path: Path) -> list[dict]:
    if not path.exists():
        return []
    records = []
    with path.open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
                datetime.fromisoformat(record["timestamp"])
                RecommendationState(record["recommendation"])
            except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
                raise ValueError(f"Invalid recommendation-history record at {path}:{line_number}: {error}") from error
            records.append(record)
    return records


def notification_decision(state: RecommendationState, session: MarketSession, history: list[dict]) -> NotificationDecision:
    """Identify a first monthly sell signal or final-session forced reminder."""
    local = session.observed_at.astimezone(NEW_YORK)
    month = (local.year, local.month)
    sold_already = any(
        RecommendationState(record["recommendation"]) in SALE_SIGNAL_STATES
        and _record_month(record) == month
        for record in history
    )
    if state in SALE_SIGNAL_STATES and not sold_already:
        return NotificationDecision(True, f"first_{state.value.lower()}")
    if not sold_already and _is_last_nasdaq_session_of_month(local) and _regular_session_has_closed(session, local):
        return NotificationDecision(True, "forced_month_end")
    return NotificationDecision(False)


def read_recipients(path: Path) -> tuple[str, ...]:
    if not path.exists():
        raise ValueError(f"Recipient list not found: {path}")
    recipients = tuple(line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip() and not line.lstrip().startswith("#"))
    if not recipients:
        raise ValueError(f"Recipient list contains no addresses: {path}")
    return recipients


def combine_recipients(*groups: tuple[str, ...]) -> tuple[str, ...]:
    """Preserve list order while ensuring an address receives only one e-mail."""
    return tuple(dict.fromkeys(address for group in groups for address in group))


def send_stdout_email(stdout: str, recipients: tuple[str, ...], subject: str) -> tuple[str, ...]:
    """Send captured report text using SMTP credentials from the environment."""
    if not recipients:
        raise ValueError("At least one email recipient is required.")
    host = os.getenv("CDNS_SMTP_HOST")
    username = os.getenv("CDNS_SMTP_USERNAME")
    password = os.getenv("CDNS_SMTP_PASSWORD")
    sender = os.getenv("CDNS_SMTP_FROM") or username
    if not host or not sender:
        raise RuntimeError("Email is not configured. Set CDNS_SMTP_HOST and CDNS_SMTP_FROM (or CDNS_SMTP_USERNAME).")
    try:
        port = int(os.getenv("CDNS_SMTP_PORT") or "587")
    except ValueError as error:
        raise RuntimeError("CDNS_SMTP_PORT must be an integer.") from error
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = ", ".join(recipients)
    message.set_content(stdout)
    use_ssl = os.getenv("CDNS_SMTP_USE_SSL", "false").lower() in {"1", "true", "yes"}
    smtp_class = smtplib.SMTP_SSL if use_ssl else smtplib.SMTP
    with smtp_class(host, port, timeout=30) as client:
        if not use_ssl:
            client.starttls()
        if username:
            if not password:
                raise RuntimeError("CDNS_SMTP_PASSWORD is required when CDNS_SMTP_USERNAME is set.")
            client.login(username, password)
        client.send_message(message)
    return recipients


def _regular_session_has_closed(session: MarketSession, observed: datetime) -> bool:
    return session.regular_close is not None and observed >= session.regular_close.astimezone(NEW_YORK)


def _record_month(record: dict) -> tuple[int, int]:
    timestamp = datetime.fromisoformat(record["timestamp"]).astimezone(NEW_YORK)
    return timestamp.year, timestamp.month


def _is_last_nasdaq_session_of_month(observed: datetime) -> bool:
    calendar = mcal.get_calendar("NASDAQ")
    month_end = (observed.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    schedule = calendar.schedule(start_date=observed.date(), end_date=month_end.date())
    return not schedule.empty and schedule.index[-1].date() == observed.date()