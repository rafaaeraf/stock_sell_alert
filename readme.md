# CDNS Monthly Sell Advisor

A transparent, advisory-only tool for evaluating potential CDNS share-sale opportunities. It does not place trades.

## Current scope: data, analysis, models, and research backtests

The application fetches and validates daily CDNS, S&P 500 (`^GSPC`), and SOXX history; calculates point-in-time-safe features; produces model diagnostics; runs calendar-month research backtests, and produces advisory recommendations. It does not place trades.

```powershell
python -m pip install -e ".[dev]"
python -m cdns_advisor data
python -m cdns_advisor analyze
python -m cdns_advisor models
python -m cdns_advisor backtest --segment test  # one compulsory sale per completed calendar month
python -m cdns_advisor simulate  # point-in-time replay of the last 36 completed months
python -m cdns_advisor recommend
python -m pytest
```

The default backtest uses non-overlapping, completed calendar months: each strategy must make exactly one sale per month, either earlier when its rule calls for it or forcibly on the final trading session. It refits models without future information and uses later prices only for scoring. It compares models with immediate sale, the tenth trading session, month-end sale, and threshold-or-month-end baselines. The optional `--backtest-mode rolling` is diagnostic only; it is not a simulation of a monthly obligation. Drawdown ends at the actual sale. Results are broken down by chronological segment, year, and decision-time S&P 500 regime.

`config.yaml` explicitly separates active from experimental models. Results are research evidence only; the experimental model cannot silently become active. `yfinance` is an unofficial Yahoo Finance interface and is used only for daily historical data at this stage.

The `recommend` command is advisory only. It detects NASDAQ regular, pre-market, after-hours, closed, holiday, and early-close states using America/New_York. It uses only active models; experimental models remain excluded. Active models pass standardized expected-return and probability evidence into a model-neutral ensemble decision engine, so models can be added without changing decision-engine code. During open or extended sessions it requires a fresh provider-supplied intraday observation and explicitly warns that provider delay is unknown. When closed it uses the latest official daily close. It may return `SELL_NOW`, `PREPARE_FOR_OPEN`, `WAIT`, or `INSUFFICIENT_DATA`; it never sends or prepares an order.

No broker connection, local database, or automated trading is included.
## Model evaluation status

The approved active models are `historical_baseline` and `ridge_return`. Two additional models remain experimental: `logistic_probability` and `nearest_neighbor_scenarios`. They provide standardized expected-return, positive-return-probability, and 10th/50th/90th scenario outputs, and are included in `python -m cdns_advisor models` and backtests.

The latest walk-forward comparison did not show a candidate that consistently exceeded the historical baseline on return. `ridge_return` was promoted as an explicitly risk-oriented second active model because it reduced drawdown in both validation and test, while accepting a modest return trade-off. Recommendation mode combines active models only.