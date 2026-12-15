"""Validated request parameters shared by the routes.

Province codes are checked against the 81 plates, and pilot-only data against
the six pilots. Date ranges have a maximum length so no request can ask for
the whole history at hourly resolution.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import HTTPException, Path, Query

from pipeline.config import PERIOD_END, PILOT_PLATES

Plate = Annotated[int, Path(ge=1, le=81, description="Province plate code, 1-81")]
Lang = Annotated[Literal["tr", "en"], Query(description="Language of texts and labels")]
Target = Literal["pm2_5", "european_aqi"]
Source = Literal["model", "station"]
PoiCategory = Literal[
    "attraction",
    "bicycle_rental",
    "bus_stop",
    "cafe",
    "cinema",
    "clinic",
    "ferry_terminal",
    "historic",
    "hospital",
    "hotel",
    "kindergarten",
    "library",
    "museum",
    "park",
    "pharmacy",
    "rail_station",
    "restaurant",
    "school",
    "theatre",
    "university",
    "worship",
]

MAX_DAILY_RANGE = timedelta(days=4 * 366)
MAX_HOURLY_RANGE = timedelta(days=31)
DEFAULT_DAYS = 90


def pilot(plate: int) -> int:
    if plate not in PILOT_PLATES:
        raise HTTPException(404, "station and traffic data are only available for the pilot cities")
    return plate


@dataclass(frozen=True)
class DateRange:
    start: date
    end: date


def date_range(
    start: date | None, end: date | None, limit: timedelta = MAX_DAILY_RANGE
) -> DateRange:
    end = end or PERIOD_END
    start = start or end - timedelta(days=DEFAULT_DAYS - 1)
    if start > end:
        raise HTTPException(422, "start must not be after end")
    if end - start > limit:
        raise HTTPException(422, f"the range may span at most {limit.days} days")
    return DateRange(start, end)


def hourly_range(start: date | None, end: date | None, last_day: date = PERIOD_END) -> DateRange:
    """Like ``date_range`` but capped at 31 days and defaulting to the last week."""
    end = end or (start + timedelta(days=6) if start else last_day)
    start = start or end - timedelta(days=6)
    return date_range(start, end, MAX_HOURLY_RANGE)


StartDate = Annotated[date | None, Query(description="First day, inclusive (YYYY-MM-DD)")]
EndDate = Annotated[date | None, Query(description="Last day, inclusive (YYYY-MM-DD)")]


def bbox(value: str | None) -> tuple[float, float, float, float] | None:
    """``min_lon,min_lat,max_lon,max_lat`` inside Turkey's extent."""
    if value is None:
        return None
    try:
        parts = tuple(float(part) for part in value.split(","))
    except ValueError:
        raise HTTPException(422, "bbox must be four numbers") from None
    if len(parts) != 4:
        raise HTTPException(422, "bbox must be four numbers")
    min_lon, min_lat, max_lon, max_lat = parts
    if not (25 <= min_lon < max_lon <= 45 and 35 <= min_lat < max_lat <= 43):
        raise HTTPException(422, "bbox must lie inside Turkey and have min < max")
    return min_lon, min_lat, max_lon, max_lat
