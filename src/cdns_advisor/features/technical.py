"""Technical indicators calculated only from data available on each observation date."""

import pandas as pd


def calculate_technical_features(prices: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of daily prices enriched with past-and-present-only indicators.

    All rolling calculations use the current row and preceding rows; none use future
    observations. The caller must supply chronologically ordered, validated OHLCV data.
    """
    result = prices.copy()
    close = result["Close"]
    high = result["High"]
    low = result["Low"]

    for window in (20, 50, 200):
        result[f"sma_{window}"] = close.rolling(window, min_periods=window).mean()

    delta = close.diff()
    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)
    average_gain = gains.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    average_loss = losses.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    relative_strength = average_gain / average_loss
    result["rsi_14"] = 100 - (100 / (1 + relative_strength))

    ema_fast = close.ewm(span=12, adjust=False, min_periods=12).mean()
    ema_slow = close.ewm(span=26, adjust=False, min_periods=26).mean()
    result["macd"] = ema_fast - ema_slow
    result["macd_signal"] = result["macd"].ewm(span=9, adjust=False, min_periods=9).mean()
    result["macd_histogram"] = result["macd"] - result["macd_signal"]

    previous_close = close.shift(1)
    true_range = pd.concat((high - low, (high - previous_close).abs(), (low - previous_close).abs()), axis=1).max(axis=1)
    result["atr_14"] = true_range.rolling(14, min_periods=14).mean()

    middle_band = close.rolling(20, min_periods=20).mean()
    standard_deviation = close.rolling(20, min_periods=20).std(ddof=0)
    result["bollinger_middle_20"] = middle_band
    result["bollinger_upper_20"] = middle_band + 2 * standard_deviation
    result["bollinger_lower_20"] = middle_band - 2 * standard_deviation

    result["relative_volume_20"] = result["Volume"] / result["Volume"].rolling(20, min_periods=20).mean()
    rolling_high = high.rolling(20, min_periods=20).max()
    rolling_low = low.rolling(20, min_periods=20).min()
    result["distance_from_high_20_pct"] = close / rolling_high - 1
    result["distance_from_low_20_pct"] = close / rolling_low - 1

    daily_return = close.pct_change(fill_method=None)
    result["return_1d"] = daily_return
    for window in (5, 10, 20):
        result[f"return_{window}d"] = close.pct_change(window, fill_method=None)
    result["volatility_20d_annualized"] = daily_return.rolling(20, min_periods=20).std(ddof=0) * (252 ** 0.5)
    return result