# CDNS Monthly Sell Advisor

A transparent, advisory-only tool for evaluating potential CDNS share-sale opportunities. It does not place trades.

## Current scope: data, analysis, models, and research backtests

The application fetches and validates daily CDNS, S&P 500 (`^GSPC`), and SOXX history; calculates point-in-time-safe features; produces model diagnostics; and runs chronological walk-forward research backtests. It does not generate a live trade decision or sell recommendation.

```powershell
python -m pip install -e ".[dev]"
python -m cdns_advisor data
python -m cdns_advisor analyze
python -m cdns_advisor models
python -m cdns_advisor backtest --segment test
python -m pytest
```

The backtest defaults to a reserved chronological test segment. It refits models before each simulated decision using only prior information, then uses later prices only to score the outcome. It compares research model rules against immediate sale, sale ten trading sessions after the decision date, fixed-horizon sale, and threshold-or-horizon baselines. Drawdown is measured only through each strategy's actual sale session. Results can be broken down by chronological segment, calendar year, and decision-time S&P 500 regime (up, flat, or down). Metrics include sale return, regret against the later realized high, non-negative fraction of available upside captured, adverse drawdown while waiting, and time to sale.

`config.yaml` explicitly separates active from experimental models. Results are research evidence only; the experimental model cannot silently become active. `yfinance` is an unofficial Yahoo Finance interface and is used only for daily historical data at this stage.

No live trading decision, broker connection, local database, or automated trading is included yet.