# Backtesting guide

This directory contains the research backtest for the CDNS Monthly Sell Advisor. It evaluates historical sale-timing rules; it does not place trades and does not produce a live recommendation.

## Run a backtest

From the repository root:

```powershell
python -m cdns_advisor backtest --segment test
```

The default `calendar_month` policy is the relevant simulation for this project: it requires exactly one sale in every completed calendar month. It starts from the first trading close of each eligible month, permits a model to choose an earlier trading-day sale, and forces a sale at that month's final trading close if no earlier sale is chosen. The in-progress month is excluded.

`rolling` remains available for model research only. Its overlapping fixed-length windows do **not** represent the monthly-sale obligation:

```powershell
python -m cdns_advisor backtest --backtest-mode rolling --segment test
```

Available chronological segments are:

- `train`: earliest eligible complete months. Initial research only.
- `validation`: next complete months. Compare changes here before reviewing the test period.
- `test`: final complete months, held out for the most credible current comparison.
- `all`: all three periods, with results kept separate in the report.

## How a monthly sale is simulated

For each complete eligible calendar month, the engine:

1. Uses the first trading close as the monthly reference price.
2. On each trading day, calculates features and fits every model from data available through that day only.
3. Accepts an early sale only when that model's decision says to sell.
4. If no early sale occurs, records a forced sale at the final trading close of the same month.
5. Uses the month's realized prices only after the decision to score results.

The later monthly maximum is evaluation-only. It never selects a sale. Models are refit without future prices, features, or labels.

## Strategies compared

The monthly backtest includes these comparators:

- `sell_immediately`: sell at the first trading close of the month.
- `sell_on_day_10`: sell on the tenth trading session, or the final session for a shorter month.
- `sell_at_month_end`: sell at the final trading close of the month.
- `threshold_or_horizon`: sell at the first close at least 5% above the monthly reference price, otherwise at month end.
- `active:*`: configured active model rules.
- `experimental:*`: research-only model rules; they cannot silently become active.

## Metrics

All averages are across monthly sale obligations for a strategy and grouping.

| Metric | Meaning | Interpretation |
| --- | --- | --- |
| `return` | Sale-price return relative to the first trading close of that month. | Higher is better, but compare it with drawdown and sample size. |
| `regret` | Difference between the month's realized high and the strategy's sale return. | Lower is better. It measures missed upside, not an attainable target. |
| `capture` | Non-negative fraction of available monthly upside captured by the sale. | Higher is better. A sale below the reference receives 0%, never a negative percentage. |
| `drawdown-to-sale` | Lowest low from the month's first session through the actual sale, relative to the monthly reference close. | Less negative means less adverse movement while waiting. It stops on the sale date. |
| `Win vs now` | Fraction of months in which the strategy's sale return was greater than selling on the first monthly session. | Higher means waiting beat immediate sale more often; it does not show the size of wins or losses. |
| `days` | Average trading sessions from the monthly reference to sale. | A shorter wait reduces exposure but may sacrifice return or upside capture. |
| `observations` / `decisions` | Number of complete monthly obligations included. | More months improve confidence; monthly cycles do not overlap. |

`Win vs now` should not stand alone: frequent small wins can still be outweighed by a few larger losses.

## Year and regime breakdowns

Results are also grouped by calendar year and S&P 500 regime at the first monthly session: `up` is at least +2% over the prior 20 sessions, `down` is at most -2%, and `flat` is between them or unavailable. These are descriptive slices; small groups are not evidence for regime-specific rules.

## Interpreting results responsibly

Prefer a strategy only if it remains reasonable from validation into held-out test months and its risk profile is acceptable. Do not promote a model merely because it holds longer in a historically rising stock: every monthly cycle ends with a sale. Current limitations include close-price execution assumptions, no transaction costs, taxes, or slippage, daily data, a small number of monthly observations, and no corporate-event or intraday modeling. Past backtest performance is not evidence that a strategy will work in the future.