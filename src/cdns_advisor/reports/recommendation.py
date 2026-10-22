"""Console presentation for a manual, explainable recommendation."""

from cdns_advisor.market_state import MarketSession
from cdns_advisor.strategy.decision_engine import Recommendation


def render_recommendation(recommendation: Recommendation, session: MarketSession, predictions) -> None:
    print("\nRECOMMENDATION")
    print(f"State: {recommendation.state}")
    print(f"Market state: {session.state} | observed: {session.observed_at.isoformat()}")
    if recommendation.reference_price is not None:
        print(f"Reference price: {recommendation.reference_price:.2f} | timestamp: {recommendation.reference_timestamp}")
    for prediction in predictions:
        print(f"Active model: {prediction.model_name} v{prediction.model_version}; expected return: {prediction.expected_return:.2%}; positive-return frequency: {prediction.probability_positive_return:.2%}")
    print("Evidence:")
    for item in recommendation.evidence: print(f"  - {item}")
    print("Risks and limitations:")
    for item in recommendation.risks: print(f"  - {item}")
    for item in recommendation.data_warnings: print(f"  - DATA WARNING: {item}")