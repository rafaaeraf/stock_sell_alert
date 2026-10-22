from datetime import UTC, datetime

import pandas as pd

from cdns_advisor.data.base import PriceData
from cdns_advisor.data.validation import validate_daily_prices


def _data(frame: pd.DataFrame) -> PriceData:
    return PriceData("CDNS", frame, "test", datetime(2026, 10, 20, tzinfo=UTC), "test")


def _frame() -> pd.DataFrame:
    index = pd.date_range("2026-10-15", periods=3, tz="America/New_York")
    return pd.DataFrame({"Open": [1, 2, 3], "High": [2, 3, 4], "Low": [0.5, 1.5, 2.5], "Close": [1.5, 2.5, 3.5], "Volume": [10, 20, 30]}, index=index)


def test_valid_daily_prices_pass_validation():
    result = validate_daily_prices(_data(_frame()), now=datetime(2026, 10, 20, tzinfo=UTC))
    assert result.valid
    assert result.row_count == 3


def test_missing_required_column_fails_validation():
    result = validate_daily_prices(_data(_frame().drop(columns="Volume")))
    assert not result.valid
    assert "Missing required columns: Volume." in result.errors


def test_duplicate_timestamps_fail_validation():
    frame = _frame()
    frame.index = pd.DatetimeIndex([frame.index[0], frame.index[0], frame.index[2]])
    result = validate_daily_prices(_data(frame))
    assert not result.valid
    assert "Duplicate observation timestamps were returned." in result.errors


def test_stale_data_is_warned_about():
    result = validate_daily_prices(_data(_frame()), now=datetime(2026, 11, 10, tzinfo=UTC), max_age_days=7)
    assert result.valid
    assert "Latest daily observation is older than 7 days." in result.warnings
