# CDNS Monthly Sell Advisor

A transparent, advisory-only tool for evaluating potential CDNS share-sale opportunities. It does not place trades.

## Milestone 1: data pipeline

The current implementation fetches daily history for CDNS, the S&P 500 (`^GSPC`), and SOXX through an initial replaceable provider, validates returned OHLCV data, and prints timestamps and data-quality warnings.

```powershell
python -m pip install -e ".[dev]"
python -m cdns_advisor data
python -m pytest
```

`yfinance` is an unofficial Yahoo Finance interface. This milestone uses it only for daily historical data, records its limitations clearly, and does not represent returned prices as real-time quotes.

No forecasts, trading signals, recommendations, backtests, local database, or automated trading are included yet.
