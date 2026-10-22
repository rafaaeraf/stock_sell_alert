# Backtesting guide

This directory contains the research backtest for the CDNS Monthly Sell Advisor. It evaluates historical sale-timing rules; it does not place trades and does not produce a live recommendation.

## Run a backtest

From the repository root:

```powershell
python -m cdns_advisor backtest --segment test
```

Available segments are:

- `train`: earliest eligible decisions. Use this only for initial research.
- `validation`: the next chronological period. Use it to compare proposed changes before touching the final test period.
- `test`: the final chronological period, held out for the most credible current comparison.
- `all`: all three periods, including a report that separates their results.

For example:

```powershell
python -m cdns_advisor backtest --segment all
```

## How a historical decision is simulated

For each eligible trading day, the engine:

1. Treats that day as the decision date and records its close as the reference price.
2. Calculates features using data up to that date only.
3. Fits each model using only rows available before or on that date.
4. Lets the rule select a sale session without seeing future prices.
5. Uses later prices only after the choice to score the outcome over the configured 20-session horizon.

The engine refits models for every decision date. It must not use future prices, future feature values, or future labels to make the historical decision. The later maximum price is used only for evaluation metrics, never as a sale rule.

## Strategies compared

The backtest includes simple comparators so a model must demonstrate value beyond obvious alternatives:

- `sell_immediately`: sell on the decision session.
- `sell_on_day_10`: sell 10 trading sessions after the decision session.
- `sell_at_horizon`: sell 20 trading sessions after the decision session.
- `threshold_or_horizon`: sell at the first closing price at least 5% above the reference price, otherwise at the horizon.
- `active:historical_baseline`: current research rule based on the active empirical-return model.
- `experimental:logistic_probability`: current research rule based on the experimental probability model.

The model rules are research implementations, not validated production decision logic. Active and experimental status is configured in `config.yaml`; experimental output cannot silently become active.

## Metrics

All averages are across the simulated decisions for the named strategy and grouping.

| Metric | Meaning | Interpretation |
| --- | --- | --- |
| `return` | Sale-price return relative to the decision-session reference close. | Higher is better, but compare it with drawdown and sample size. |
| `regret` | Difference between the realized high during the full 20-session evaluation horizon and the strategy's sale return. | Lower is better. It measures missed upside, not an attainable target. |
| `capture` | Non-negative fraction of available upside captured by the sale. | Higher is better. A sale below the reference price receives 0%, never a negative percentage. |
| `drawdown-to-sale` | Lowest low from the decision session through the strategy's actual sale session, relative to the reference close. | Less negative is lower adverse movement while waiting. It stops when the strategy sells. |
| `Win vs now` | Fraction of decisions where the strategy sale return was greater than selling immediately at the decision-session close. | Higher means waiting beat an immediate sale more often; it does not show the size of wins or losses. |
| `days` | Average trading sessions from decision to sale. | A shorter wait can reduce exposure but may sacrifice return or upside capture. |
| `observations` / `decisions` | Number of simulated sale decisions included. | More observations improve confidence, but overlapping rolling windows still make observations dependent. |

`Win vs now` should never be considered alone: a strategy can win often but still have a poor average return because its losses are larger than its wins.

## Year and regime breakdowns

The report also groups results by calendar year and market regime. A regime is assigned at the decision date using the S&P 500's trailing 20-session return:

- `up`: at least +2%
- `down`: at most -2%
- `flat`: between -2% and +2%, or unavailable

These are descriptive slices, not evidence for regime-specific trading rules. A regime/year group may be small, and the rolling decision horizons overlap, so the observations are not independent.

## Interpreting results responsibly

Prefer a strategy only when it performs reasonably consistently from validation into the held-out test period and has a risk profile you accept. A strong validation result followed by a weak test result is evidence against promotion, not a signal to retune the rule on the same test period.

Current limitations include daily-close execution assumptions, no transaction costs or taxes, no slippage, overlapping decision windows, a single-stock history, and no corporate-event or intraday modeling. Past backtest performance is not evidence that a strategy will work in the future.