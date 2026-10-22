"""Concise exploratory analysis output; deliberately no trading recommendation."""

import pandas as pd


def render_exploratory_report(features: pd.DataFrame, symbol: str) -> None:
    latest = features.iloc[-1]
    print("6. Exploratory analysis report ...")
    print(f"  {symbol} reference: {latest['Close']:.2f} at {features.index[-1]}")
    for label, column in (
        ("SMA (20 / 50 / 200)", "sma_20,sma_50,sma_200"),
        ("RSI (14)", "rsi_14"),
        ("MACD / signal", "macd,macd_signal"),
        ("ATR (14)", "atr_14"),
        ("20d return / annualized volatility", "return_20d,volatility_20d_annualized"),
        ("Distance from 20d high / low", "distance_from_high_20_pct,distance_from_low_20_pct"),
    ):
        values = [_format_value(latest[name]) for name in column.split(",")]
        print(f"  {label}: {' / '.join(values)}")
    for column in [name for name in features.columns if name.startswith("relative_return_vs_")]:
        print(f"  {column}: {_format_value(latest[column])}")
    print("  Status: exploratory analysis only - no sell recommendation is generated.")


def _format_value(value: object) -> str:
    if value is None or pd.isna(value):
        return "not yet available"
    numeric = float(value)
    return f"{numeric:.2%}" if abs(numeric) <= 1 else f"{numeric:.2f}"