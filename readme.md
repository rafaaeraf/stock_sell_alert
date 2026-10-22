# CDNS Monthly Sell Advisor

A transparent, advisory-only tool for evaluating potential CDNS share-sale opportunities. It does not place trades.

## Current scope: data, exploratory analysis, and model diagnostics

The application fetches and validates daily CDNS, S&P 500 (`^GSPC`), and SOXX history; calculates point-in-time-safe technical and market-context features; and can display model diagnostics. It does not generate a trade decision or sell recommendation.

```powershell
python -m pip install -e ".[dev]"
python -m cdns_advisor data
python -m cdns_advisor analyze
python -m cdns_advisor models
python -m pytest
```

`config.yaml` explicitly separates `active` from `experimental` models. The active `historical_baseline` reports the empirical distribution of 20-session historical returns. The experimental `logistic_probability` estimates the probability of a positive 20-session return from a small, documented feature set. Experimental output is diagnostic only and cannot silently become active.

`yfinance` is an unofficial Yahoo Finance interface and is used only for daily historical data at this stage. A trailing incomplete daily observation is excluded and reported as a warning rather than treated as an official close.

No trading decision, recommendation, backtest, local database, or automated trading is included yet.