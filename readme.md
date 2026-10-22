# CDNS Monthly Sell Advisor

A transparent, advisory-only tool for evaluating potential CDNS share-sale opportunities. It does not place trades.

## Current scope: data pipeline and exploratory analysis

The application fetches daily history for CDNS, the S&P 500 (`^GSPC`), and SOXX through a replaceable provider; validates returned OHLCV data; then can calculate point-in-time-safe technical indicators and market/sector context. The analysis command reports facts and indicators only — it produces no forecast or sell recommendation.

```powershell
python -m pip install -e ".[dev]"
python -m cdns_advisor data
python -m cdns_advisor analyze
python -m pytest
```

Configuration defaults are in `config.yaml`. `yfinance` is an unofficial Yahoo Finance interface and is used only for daily historical data at this stage. A trailing incomplete daily observation is excluded and reported as a warning rather than treated as an official close.

No forecasts, trading signals, recommendations, backtests, local database, or automated trading are included yet.