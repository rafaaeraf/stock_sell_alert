"""Detailed, readable diagnostics for model comparison; no decision is made here."""

from cdns_advisor.models.registry import ModelRegistration


def render_model_results(registrations: tuple[ModelRegistration, ...], features) -> None:
    print("\nMODEL DIAGNOSTICS")
    for registration in registrations:
        model = registration.model
        model.fit(features)
        result = model.predict(features)
        print(f"\n[{registration.status.upper()}] {result.model_name} v{result.model_version}")
        print(f"  Contract: horizon={result.horizon_sessions} sessions | required features={', '.join(model.required_features)}")
        print(f"  Reference: {result.reference_price:.2f} at {result.reference_timestamp}")
        print(f"  Expected return: {_percent(result.expected_return)} | P(positive return): {_percent(result.probability_positive_return)}")
        print(f"  Scenario price range (10% / 50% / 90%): {_price(result.lower_price)} / {_price(result.median_price)} / {_price(result.upper_price)}")
        if result.diagnostics:
            print("  Diagnostics:")
            for key, value in result.diagnostics.items(): print(f"    - {key}: {value}")
    print("\nStatus: diagnostics only. Model output does not itself constitute a sell decision.")


def _percent(value): return "not available" if value is None else f"{value:.2%}"
def _price(value): return "not available" if value is None else f"{value:.2f}"