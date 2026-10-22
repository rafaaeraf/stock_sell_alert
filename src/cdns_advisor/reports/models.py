"""Model-output reporting without a decision or recommendation layer."""

from cdns_advisor.models.registry import ModelRegistration


def render_model_results(registrations: tuple[ModelRegistration, ...], features) -> None:
    print("6. Model execution ...")
    for registration in registrations:
        model = registration.model
        model.fit(features)
        result = model.predict(features)
        print(f"  [{registration.status}] {result.model_name} v{result.model_version}")
        print(f"    horizon: {result.horizon_sessions} sessions; reference: {result.reference_price:.2f}")
        if result.expected_return is not None:
            print(f"    empirical expected return: {result.expected_return:.2%}; positive-return frequency: {result.probability_positive_return:.2%}")
            print(f"    empirical 10th / 50th / 90th price: {result.lower_price:.2f} / {result.median_price:.2f} / {result.upper_price:.2f}")
        else:
            print(f"    experimental probability of positive return: {result.probability_positive_return:.2%}")
        print(f"    diagnostics: {result.diagnostics}")
    print("  Status: model outputs only - no decision or sell recommendation is generated.")