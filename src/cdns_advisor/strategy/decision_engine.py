"""Conservative ensemble decision logic; no model implementation knowledge lives here."""

from dataclasses import dataclass, field
from enum import StrEnum

from cdns_advisor.market_state import MarketState
from cdns_advisor.strategy.contracts import DecisionContext, ModelDecisionInput


class RecommendationState(StrEnum):
    SELL_NOW = "SELL_NOW"
    PREPARE_FOR_OPEN = "PREPARE_FOR_OPEN"
    WAIT = "WAIT"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


class ModelSignal(StrEnum):
    SELL_SUPPORTING = "SELL-SUPPORTING"
    WAIT_SUPPORTING = "WAIT-SUPPORTING"
    NEUTRAL = "NEUTRAL"
    UNUSABLE = "UNUSABLE"


@dataclass(frozen=True)
class DecisionDiagnostics:
    usable_inputs: int
    sell_support_count: int
    wait_support_count: int
    net_sell_votes: int
    distance_from_high_20_pct: float | None
    near_high: bool
    threshold_met: bool


@dataclass(frozen=True)
class Recommendation:
    state: RecommendationState
    reference_price: float | None
    reference_timestamp: object | None
    evidence: tuple[str, ...] = field(default_factory=tuple)
    risks: tuple[str, ...] = field(default_factory=tuple)
    data_warnings: tuple[str, ...] = field(default_factory=tuple)
    diagnostics: DecisionDiagnostics | None = None


def classify_model_signal(signal: ModelDecisionInput) -> ModelSignal:
    """Classify raw standardized model evidence without applying ensemble gates."""
    if signal.expected_return is None or signal.probability_positive_return is None:
        return ModelSignal.UNUSABLE
    if signal.expected_return <= 0 or signal.probability_positive_return <= 0.45:
        return ModelSignal.SELL_SUPPORTING
    if signal.expected_return >= 0.03 and signal.probability_positive_return >= 0.60:
        return ModelSignal.WAIT_SUPPORTING
    return ModelSignal.NEUTRAL


def decide(context: DecisionContext) -> Recommendation:
    """Combine active-model evidence using transparent, conservative sell gates.

    A model is sell-supporting at expected return <= 0 or P(positive) <= 45%.
    It is wait-supporting at expected return >= 3% and P(positive) >= 60%.
    Selling requires two net sell votes, or one net sell vote while within 2% of
    the 20-session high. The gate is deliberately independent of model classes.
    """
    if context.reference_price is None or context.reference_timestamp is None:
        return _insufficient(context, "A current reference price and timestamp are required.")
    usable = tuple(signal for signal in context.model_inputs if classify_model_signal(signal) != ModelSignal.UNUSABLE)
    if not usable:
        return _insufficient(context, "No active model supplied usable standardized decision evidence.")

    signals = {signal: classify_model_signal(signal) for signal in usable}
    sell_support = tuple(signal for signal, classification in signals.items() if classification == ModelSignal.SELL_SUPPORTING)
    wait_support = tuple(signal for signal, classification in signals.items() if classification == ModelSignal.WAIT_SUPPORTING)
    near_high = context.distance_from_high_20_pct is not None and context.distance_from_high_20_pct >= -0.02
    net_sell_votes = max(len(sell_support) - len(wait_support), 0)
    threshold_met = net_sell_votes >= 2 or (net_sell_votes >= 1 and near_high)
    diagnostics = DecisionDiagnostics(len(usable), len(sell_support), len(wait_support), net_sell_votes, context.distance_from_high_20_pct, near_high, threshold_met)

    evidence = [f"Vote summary: {len(sell_support)} sell-supporting - {len(wait_support)} wait-supporting = {net_sell_votes} net sell vote(s)."]
    evidence.extend(f"{signal.source} supports selling (expected return {signal.expected_return:.2%}; positive-return probability {signal.probability_positive_return:.2%})." for signal in sell_support)
    evidence.extend(f"{signal.source} supports waiting (expected return {signal.expected_return:.2%}; positive-return probability {signal.probability_positive_return:.2%})." for signal in wait_support)
    if context.distance_from_high_20_pct is None:
        evidence.append("20-session-high proximity is unavailable, so it cannot confirm a one-vote sell signal.")
    elif near_high:
        evidence.append(f"Daily close is within 2% of its trailing 20-session high ({context.distance_from_high_20_pct:.2%} below/above high).")
    else:
        evidence.append(f"Daily close is {context.distance_from_high_20_pct:.2%} below its trailing 20-session high; within 2% is required to confirm one net sell vote.")

    risks = (
        "This is an advisory ensemble rule based on historical model output, not a price prediction.",
        "The quantity to sell and any order placement remain the user's responsibility.",
        "Only models configured as active are included in this decision.",
    )
    if threshold_met:
        state = RecommendationState.SELL_NOW if context.session.state == MarketState.REGULAR else RecommendationState.PREPARE_FOR_OPEN
        return Recommendation(state, context.reference_price, context.reference_timestamp, tuple(evidence), risks, context.data_warnings, diagnostics)
    evidence.append("Sell gate not met: require 2 net sell votes, or 1 net sell vote plus price within 2% of the 20-session high.")
    return Recommendation(RecommendationState.WAIT, context.reference_price, context.reference_timestamp, tuple(evidence), risks, context.data_warnings, diagnostics)


def _insufficient(context: DecisionContext, reason: str) -> Recommendation:
    return Recommendation(RecommendationState.INSUFFICIENT_DATA, context.reference_price, context.reference_timestamp, (reason,), data_warnings=context.data_warnings)