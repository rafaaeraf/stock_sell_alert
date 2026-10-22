from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import pandas as pd

from cdns_advisor.data.base import PriceData

REQUIRED_COLUMNS = frozenset({"Open", "High", "Low", "Close", "Volume"})


@dataclass(frozen=True)
class ValidationResult:
    valid: bool
    row_count: int
    first_observation: datetime | None
    last_observation: datetime | None
    errors: tuple[str, ...] = field(default_factory=tuple)
    warnings: tuple[str, ...] = field(default_factory=tuple)


def validate_daily_prices(data: PriceData, *, now: datetime | None = None, max_age_days: int = 7) -> ValidationResult:
    frame = data.prices
    errors: list[str] = []
    warnings: list[str] = list(data.warnings)
    current_time = now or datetime.now(UTC)
    if frame.empty:
        return ValidationResult(False, 0, None, None, ("No price observations were returned.",), tuple(warnings))
    if not isinstance(frame.index, pd.DatetimeIndex):
        return ValidationResult(False, len(frame), None, None, ("Observations must use a DatetimeIndex.",), tuple(warnings))
    missing = REQUIRED_COLUMNS - set(frame.columns)
    if missing:
        errors.append(f"Missing required columns: {', '.join(sorted(missing))}.")
    if not frame.index.is_monotonic_increasing:
        errors.append("Observation timestamps are not in chronological order.")
    if frame.index.has_duplicates:
        errors.append("Duplicate observation timestamps were returned.")
    if frame.index.tz is None:
        warnings.append("Observation timestamps are timezone-naive; provider timezone is not preserved.")
    available = list(REQUIRED_COLUMNS & set(frame.columns))
    if available and frame[available].isna().any().any():
        errors.append("Required OHLCV fields contain missing values.")
    if "Volume" in frame and (frame["Volume"] < 0).any():
        errors.append("Volume contains negative values.")
    for column in ("Open", "High", "Low", "Close"):
        if column in frame and (frame[column] <= 0).any():
            errors.append(f"{column} contains non-positive prices.")
    if {"High", "Low"}.issubset(frame.columns) and (frame["High"] < frame["Low"]).any():
        errors.append("High is lower than Low for one or more observations.")
    first, last = frame.index.min().to_pydatetime(), frame.index.max().to_pydatetime()
    if _as_utc(current_time) - _as_utc(last) > timedelta(days=max_age_days):
        warnings.append(f"Latest daily observation is older than {max_age_days} days.")
    return ValidationResult(not errors, len(frame), first, last, tuple(errors), tuple(warnings))


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
