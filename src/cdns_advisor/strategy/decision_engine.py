"""Conservative, explainable advisory rule. This module never submits orders."""

from dataclasses import dataclass, field
from enum import StrEnum

import pandas as pd

from cdns_advisor.market_state import MarketState, MarketSession
from cdns_advisor.models.base import PredictionResult


class RecommendationState(StrEnum):
    SELL_NOW = "SELL_NOW"
    PREPARE_FOR_OPEN = "PREPARE_FOR_OPEN"
    WAIT = "WAIT"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


@dataclass(frozen=True)
class Recommendation:
    state: RecommendationState
    reference_price: float | None
    reference_timestamp: object | None
    evidence: tuple[str, ...] = field(default_factory=tuple)
    risks: tuple[str, ...] = field(default_factory=tuple)
    data_warnings: tuple[str, ...] = field(default_factory=tuple)


def decide(session: MarketSession, reference_price: float | None, reference_timestamp, active_predictions: tuple[PredictionResult, ...], features: pd.DataFrame, data_warnings: tuple[str, ...] = ()) -> Recommendation:
    """Apply a documented rule using active predictions only.

    A sell-oriented state needs two independent signals: weak expected upside/probability
    and/or a price close to its trailing 20-session high. Missing requirements fail safe.
    """
    if reference_price is None or reference_timestamp is None or not active_predictions:
        return Recommendation(RecommendationState.INSUFFICIENT_DATA, reference_price, reference_timestamp, ("Required current reference price or active-model output is unavailable.",), data_warnings=data_warnings)
    baseline = next((prediction for prediction in active_predictions if prediction.expected_return is not None), None)
    if baseline is None or baseline.probability_positive_return is None:
        return Recommendation(RecommendationState.INSUFFICIENT_DATA, reference_price, reference_timestamp, ("No active model supplied a usable return distribution.",), data_warnings=data_warnings)
    latest = features.iloc[-1]
    distance_high = latest.get("distance_from_high_20_pct")
    score, evidence = 0, []
    if baseline.expected_return <= 0:
        score += 1; evidence.append("Active baseline has non-positive expected 20-session return.")
    if baseline.probability_positive_return <= 0.45:
        score += 1; evidence.append("Active baseline assigns 45% or less probability to a positive 20-session return.")
    if pd.notna(distance_high) and distance_high >= -0.02:
        score += 1; evidence.append("Daily close is within 2% of its trailing 20-session high.")
    if baseline.expected_return >= 0.03 and baseline.probability_positive_return >= 0.60:
        score -= 1; evidence.append("Active baseline indicates material expected upside with a strong positive-return frequency.")
    risks = (
        "This is an advisory rule based on historical distributions, not a price prediction.",
        "The quantity to sell and any order placement remain the user's responsibility.",
        "Experimental models are excluded from this decision.",
    )
    if score >= 2:
        state = RecommendationState.SELL_NOW if session.state == MarketState.REGULAR else RecommendationState.PREPARE_FOR_OPEN
        return Recommendation(state, reference_price, reference_timestamp, tuple(evidence), risks, data_warnings)
    evidence.append("The conservative sell threshold of two signals was not met.")
    return Recommendation(RecommendationState.WAIT, reference_price, reference_timestamp, tuple(evidence), risks, data_warnings)