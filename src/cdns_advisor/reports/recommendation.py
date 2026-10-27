"""Console presentation with individual active-model and ensemble advisory views."""

from statistics import mean

from cdns_advisor.market_state import MarketSession
from cdns_advisor.strategy.decision_engine import Recommendation


def render_recommendation(ensemble: Recommendation, session: MarketSession, model_recommendations) -> None:
    print("\nMODEL RECOMMENDATIONS")
    for prediction, recommendation in model_recommendations:
        print(f"\n[{prediction.model_name} v{prediction.model_version}]")
        print(f"  State: {recommendation.state}")
        print(f"  Expected return: {_percent(prediction.expected_return)} | P(positive return): {_percent(prediction.probability_positive_return)}")
        print(f"  Scenario prices (10% / 50% / 90%): {_price(prediction.lower_price)} / {_price(prediction.median_price)} / {_price(prediction.upper_price)}")
        for item in recommendation.evidence: print(f"  - {item}")

    predictions = [prediction for prediction, _ in model_recommendations]
    expected = [prediction.expected_return for prediction in predictions if prediction.expected_return is not None]
    probabilities = [prediction.probability_positive_return for prediction in predictions if prediction.probability_positive_return is not None]
    print("\nGENERAL RECOMMENDATION")
    print(f"State: {ensemble.state}")
    print(f"Market state: {session.state} | observed: {session.observed_at.isoformat()}")
    if ensemble.reference_price is not None:
        print(f"Reference price: {ensemble.reference_price:.2f} | timestamp: {ensemble.reference_timestamp}")
    print(f"Active ensemble: {len(predictions)} model(s) | mean expected return: {_percent(mean(expected)) if expected else None} | mean P(positive return): {_percent(mean(probabilities)) if probabilities else None}")
    print("Ensemble decision evidence:")
    for item in ensemble.evidence: print(f"  - {item}")
    print("Risks and limitations:")
    for item in ensemble.risks: print(f"  - {item}")
    for item in ensemble.data_warnings: print(f"  - DATA WARNING: {item}")
    print("Use 'python -m cdns_advisor models' for full diagnostics and training details.")


def _percent(value): return "not available" if value is None else f"{value:.2%}"
def _price(value): return "not available" if value is None else f"{value:.2f}"