"""Shared helpers for the Open-Meteo air quality and weather APIs."""

import logging
from collections.abc import Iterator, Sequence
from datetime import date

import geopandas as gpd
import pandas as pd

from pipeline import http
from pipeline.config import RAW

log = logging.getLogger(__name__)

PAUSE_S = 8.0


def province_centres(plates: Sequence[int] | None = None) -> pd.DataFrame:
    """Capital coordinates per province, from the boundaries step."""
    provinces = gpd.read_file(RAW / "geo" / "provinces.geojson")
    centres = pd.DataFrame(provinces[["plate", "centre_lat", "centre_lon"]])
    if plates is not None:
        centres = centres[centres["plate"].isin(plates)]
    return centres.reset_index(drop=True)


def year_chunks(start: date, end: date) -> Iterator[tuple[date, date]]:
    """Split a period into calendar-year pieces so each response stays small."""
    for year in range(start.year, end.year + 1):
        yield max(start, date(year, 1, 1)), min(end, date(year, 12, 31))


def hourly_frame(payload: dict[str, object], variables: Sequence[str]) -> pd.DataFrame:
    hourly = payload["hourly"]
    if not isinstance(hourly, dict):
        raise ValueError("response has no hourly block")
    frame = pd.DataFrame({"time": pd.to_datetime(hourly["time"], utc=True)})
    for variable in variables:
        frame[variable] = pd.to_numeric(pd.Series(hourly[variable]), errors="coerce")
    return frame


def fetch_hourly(
    url: str,
    centres: pd.DataFrame,
    variables: Sequence[str],
    start: date,
    end: date,
    extra: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Hourly series in UTC for every centre, stacked into one long table."""
    pieces = []
    rows = zip(
        centres["plate"].tolist(),
        centres["centre_lat"].tolist(),
        centres["centre_lon"].tolist(),
        strict=True,
    )
    for plate, lat, lon in rows:
        for chunk_start, chunk_end in year_chunks(start, end):
            params = {
                "latitude": lat,
                "longitude": lon,
                "hourly": ",".join(variables),
                "start_date": chunk_start.isoformat(),
                "end_date": chunk_end.isoformat(),
                "timezone": "GMT",
                **(extra or {}),
            }
            # A year of hourly data counts as many calls against Open-Meteo's
            # free quota (5,000 an hour); the pause keeps a full 81-province
            # pull under it. Cached responses skip the pause.
            payload = http.get_json(url, params=params, pause=PAUSE_S)
            frame = hourly_frame(payload, variables)
            frame.insert(0, "plate", plate)
            pieces.append(frame)
        log.info("open-meteo: plate %02d done", plate)
    return pd.concat(pieces, ignore_index=True)
