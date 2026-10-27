"""Conservative ensemble decision logic; no model implementation knowledge lives here."""

from dataclasses import dataclass, field
from enum import StrEnum

from cdns_advisor.market_state import MarketState
from cdns_advisor.strategy.contracts import DecisionContext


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


def decide(context: DecisionContext) -> Recommendation:
    """Combine standardized active-model inputs and independent technical context.

    A model supports selling when its expected return is non-positive or its
    probability of a positive return is at most 45%. It supports waiting when
    expected return is at least 3% and that probability is at least 60%.
    A sell-oriented state requires either two net model votes, or one net model
    vote plus price within 2% of the 20-session high.
    """
    if context.reference_price is None or context.reference_timestamp is None:
        return _insufficient(context, "A current reference price and timestamp are required.")
    usable = tuple(signal for signal in context.model_inputs if signal.expected_return is not None and signal.probability_positive_return is not None)
    if not usable:
        return _insufficient(context, "No active model supplied usable standardized decision evidence.")

    sell_support = [signal for signal in usable if signal.expected_return <= 0 or signal.probability_positive_return <= 0.45]
    wait_support = [signal for signal in usable if signal.expected_return >= 0.03 and signal.probability_positive_return >= 0.60]
    near_high = context.distance_from_high_20_pct is not None and context.distance_from_high_20_pct >= -0.02
    net_sell_votes = max(len(sell_support) - len(wait_support), 0)
    evidence = [f"Active ensemble: {len(sell_support)} sell-supporting and {len(wait_support)} wait-supporting model inputs."]
    evidence.extend(f"{signal.source} supports selling (expected return {signal.expected_return:.2%}; positive-return probability {signal.probability_positive_return:.2%})." for signal in sell_support)
    evidence.extend(f"{signal.source} supports waiting (expected return {signal.expected_return:.2%}; positive-return probability {signal.probability_positive_return:.2%})." for signal in wait_support)
    if near_high:
        evidence.append("Daily close is within 2% of its trailing 20-session high.")

    risks = (
        "This is an advisory ensemble rule based on historical model output, not a price prediction.",
        "The quantity to sell and any order placement remain the user's responsibility.",
        "Only models configured as active are included in this decision.",
    )
    if net_sell_votes >= 2 or (net_sell_votes >= 1 and near_high):
        state = RecommendationState.SELL_NOW if context.session.state == MarketState.REGULAR else RecommendationState.PREPARE_FOR_OPEN
        return Recommendation(state, context.reference_price, context.reference_timestamp, tuple(evidence), risks, context.data_warnings)
    evidence.append("The ensemble did not meet the conservative sell threshold.")
    return Recommendation(RecommendationState.WAIT, context.reference_price, context.reference_timestamp, tuple(evidence), risks, context.data_warnings)


def _insufficient(context: DecisionContext, reason: str) -> Recommendation:
    return Recommendation(RecommendationState.INSUFFICIENT_DATA, context.reference_price, context.reference_timestamp, (reason,), data_warnings=context.data_warnings)