"""Clear, action-oriented console presentation for recommendation mode."""

from statistics import mean

from cdns_advisor.market_state import MarketSession
from cdns_advisor.strategy.contracts import as_decision_input
from cdns_advisor.strategy.decision_engine import ModelSignal, Recommendation, RecommendationState, classify_model_signal


def render_recommendation(ensemble: Recommendation, session: MarketSession, model_recommendations) -> None:
    """Render model evidence separately from the final ensemble action."""
    predictions = [prediction for prediction, _ in model_recommendations]
    expected = [prediction.expected_return for prediction in predictions if prediction.expected_return is not None]
    probabilities = [prediction.probability_positive_return for prediction in predictions if prediction.probability_positive_return is not None]

    print("\nGENERAL RECOMMENDATION")
    print("=" * 72)
    print(f"ACTION: {ensemble.state}")
    print(f"Meaning: {_action_meaning(ensemble.state)}")
    print(f"Market: {session.state} | observed: {session.observed_at.isoformat()}")
    if ensemble.reference_price is not None:
        print(f"Reference: {_price(ensemble.reference_price)} at {ensemble.reference_timestamp}")
    print(f"Active ensemble: {len(predictions)} model(s) | unweighted mean expected return: {_percent(mean(expected)) if expected else None} | mean P(positive): {_percent(mean(probabilities)) if probabilities else None}")
    _render_gate(ensemble)

    print("\nMODEL EVIDENCE")
    print("Raw signal is the model's evidence classification. Standalone state applies the same conservative sell gate to that model alone.")
    for prediction, standalone in model_recommendations:
        signal = classify_model_signal(as_decision_input(prediction))
        print(f"\n[{prediction.model_name} v{prediction.model_version}]")
        print(f"  Raw signal: {signal} | Standalone conservative state: {standalone.state}")
        print(f"  Expected return: {_percent(prediction.expected_return)} | P(positive return): {_percent(prediction.probability_positive_return)}")
        print(f"  Scenario prices (10% / 50% / 90%): {_price(prediction.lower_price)} / {_price(prediction.median_price)} / {_price(prediction.upper_price)}")
        print(f"  Interpretation: {_signal_meaning(signal, standalone.state)}")

    if ensemble.data_warnings:
        print("\nDATA WARNINGS")
        for item in ensemble.data_warnings:
            print(f"  - {item}")
    print("\nIMPORTANT LIMITATIONS")
    for item in ensemble.risks:
        print(f"  - {item}")
    print("  - Raw model signals are not orders. The final action applies the configured ensemble gate.")
    print("Use 'python -m cdns_advisor models' for diagnostics and 'backtest' or 'simulate' for historical research.")


def _render_gate(ensemble: Recommendation) -> None:
    diagnostics = ensemble.diagnostics
    print("\nDECISION GATE")
    if diagnostics is None:
        print("  No vote diagnostics are available because the recommendation lacks usable decision inputs.")
        for item in ensemble.evidence:
            print(f"  - {item}")
        return
    print(f"  Votes: {diagnostics.sell_support_count} sell-supporting - {diagnostics.wait_support_count} wait-supporting = {diagnostics.net_sell_votes} net sell vote(s).")
    if diagnostics.distance_from_high_20_pct is None:
        print("  20-session-high confirmation: unavailable (one-vote sell confirmation cannot be used).")
    else:
        confirmation = "YES" if diagnostics.near_high else "NO"
        print(f"  20-session-high confirmation: {confirmation} | {_high_distance_text(diagnostics.distance_from_high_20_pct)} | requires no more than 2.00% below the high.")
    if diagnostics.threshold_met:
        print("  Result: SELL GATE MET - either 2 net sell votes, or 1 net sell vote with 20-session-high confirmation.")
    else:
        print("  Result: SELL GATE NOT MET - requires 2 net sell votes, or 1 net sell vote with 20-session-high confirmation.")



def _high_distance_text(distance: float) -> str:
    if distance < 0:
        return f"close is {abs(distance):.2%} below the 20-session high"
    return f"close is {distance:.2%} above the 20-session high"
def _action_meaning(state: RecommendationState) -> str:
    meanings = {
        RecommendationState.SELL_NOW: "The active ensemble meets its sell gate during the regular session. This is advisory; you choose whether and how much to sell.",
        RecommendationState.PREPARE_FOR_OPEN: "The active ensemble meets its sell gate outside the regular session. Consider reassessing or preparing for the next open; no order is placed.",
        RecommendationState.WAIT: "The active ensemble does not currently meet its conservative sell gate. Reassess with the next run or if market conditions materially change.",
        RecommendationState.INSUFFICIENT_DATA: "No reliable action is issued because required decision inputs are unavailable.",
    }
    return meanings[state]


def _signal_meaning(signal: ModelSignal, standalone_state: RecommendationState) -> str:
    if signal == ModelSignal.SELL_SUPPORTING:
        return f"This model contributes one sell vote. Its standalone state is {standalone_state} because a single vote still needs 20-session-high confirmation."
    if signal == ModelSignal.WAIT_SUPPORTING:
        return "This model contributes one wait vote, reducing the ensemble's net sell votes."
    if signal == ModelSignal.NEUTRAL:
        return "This model is neither strongly sell-supporting nor strongly wait-supporting under the configured thresholds."
    return "This model lacks usable expected-return or probability evidence for the decision rule."


def _percent(value):
    return "not available" if value is None else f"{value:.2%}"


def _price(value):
    return "not available" if value is None else f"${value:.2f}"