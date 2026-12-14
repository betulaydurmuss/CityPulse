"""Fetch measured air quality from the National Air Quality Monitoring Network.

The Ministry's station download page (sim.csb.gov.tr) loads its station list
and readings from two JSON endpoints behind the form. This script calls the
same endpoints: it opens the page once for the session cookie and the
anti-forgery token, reads the station list, keeps the fixed stations within
30 km of each pilot city's provincial capital, and downloads hourly readings
one station-year at a time.

Readings come in local time (Europe/Istanbul) and are stored in UTC under
``data/raw/stations/<plate>/<station id>_<year>.parquet``; the station list
goes to ``data/raw/stations/stations.csv``. A station-year already on disk is
not requested again, except the current year, which is always refreshed.
"""

import argparse
import json
import logging
import math
import re
import time
from datetime import date
from typing import Any

import geopandas as gpd
import pandas as pd

from pipeline import http
from pipeline.config import PERIOD_START, PILOT_CITIES, RAW
from pipeline.provinces import try_plate_for

log = logging.getLogger(__name__)

# Station ids name files on disk; the portal's ids are GUIDs or numbers.
STATION_ID = re.compile(r"[A-Za-z0-9-]{1,64}")

BASE = "https://sim.csb.gov.tr/STN/STN_Report"
PAGE = f"{BASE}/StationDataDownloadNew"
PARAMETERS = ("PM10", "PM25", "SO2", "CO", "NO2", "NOX", "NO", "O3")
COLUMNS = {
    "PM10": "pm10",
    "PM25": "pm2_5",
    "SO2": "sulphur_dioxide",
    "CO": "carbon_monoxide",
    "NO2": "nitrogen_dioxide",
    "NOX": "nitrogen_oxides",
    "NO": "nitrogen_monoxide",
    "O3": "ozone",
}
HOURLY = 8
RADIUS_KM = 30
PAUSE_S = 1.0
TOKEN = re.compile(r'name="__RequestVerificationToken" type="hidden" value="([^"]+)"')
POINT = re.compile(r"POINT \(([-\d.]+) ([-\d.]+)\)")
EXCLUDED = re.compile(r"EMEP|Seyyar", re.IGNORECASE)


class Portal:
    def __init__(self) -> None:
        page = http.get(PAGE, use_cache=False).decode("utf-8")
        match = TOKEN.search(page)
        if match is None:
            raise RuntimeError("the station page no longer carries a request token")
        self.token = match.group(1)

    def post(self, endpoint: str, fields: dict[str, Any]) -> Any:
        body = http.post(
            f"{BASE}/{endpoint}",
            data={"__RequestVerificationToken": self.token, "StationType": 1, **fields},
            headers={"X-Requested-With": "XMLHttpRequest", "Referer": PAGE},
            use_cache=False,
            timeout=600,
            pause=PAUSE_S,
        )
        reply = json.loads(body)
        if not reply.get("Result"):
            raise RuntimeError(f"{endpoint} refused the request: {reply.get('Message')}")
        return reply["Object"]


def _distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    rlat1, rlat2 = math.radians(lat1), math.radians(lat2)
    dlat, dlon = rlat2 - rlat1, math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(rlat1) * math.cos(rlat2) * math.sin(dlon / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(a))


def select_stations(defaults: dict[str, Any]) -> pd.DataFrame:
    provinces = gpd.read_file(RAW / "geo" / "provinces.geojson").set_index("plate")
    city_plate = {entry["Id"]: try_plate_for(entry["Name"]) for entry in defaults["CityId"]}
    pilots = {city.plate for city in PILOT_CITIES}
    rows = []
    for station in defaults["StationIds"]:
        plate = city_plate.get(station.get("CityId"))
        point = POINT.match(station.get("Location") or "")
        title = station.get("Station_Title") or station.get("Name") or ""
        if plate not in pilots or point is None or station.get("IsPortable"):
            continue
        if EXCLUDED.search(title):
            continue
        lon, lat = float(point.group(1)), float(point.group(2))
        centre = provinces.loc[plate]
        distance = _distance_km(lat, lon, centre["centre_lat"], centre["centre_lon"])
        if distance <= RADIUS_KM:
            # The id names a file on disk, so the portal's value must not be a path.
            if not STATION_ID.fullmatch(str(station["id"])):
                log.warning("skipping station with unexpected id %r", station["id"])
                continue
            rows.append(
                {
                    "station_id": station["id"],
                    "name": title,
                    "plate": plate,
                    "lat": lat,
                    "lon": lon,
                    "distance_km": round(distance, 2),
                }
            )
    return pd.DataFrame(rows).sort_values(["plate", "distance_km"]).reset_index(drop=True)


def readings_frame(records: list[dict[str, Any]], station_id: str) -> pd.DataFrame:
    frame = pd.DataFrame.from_records(records)
    if frame.empty:
        return pd.DataFrame(columns=["time", "station_id", *COLUMNS.values()])
    local = pd.to_datetime(frame["ReadTime"])
    frame["time"] = local.dt.tz_localize("Europe/Istanbul").dt.tz_convert("UTC")
    frame["station_id"] = station_id
    for source in PARAMETERS:
        if source not in frame:
            frame[source] = float("nan")
    frame = frame.rename(columns=COLUMNS)
    values = frame[list(COLUMNS.values())].apply(pd.to_numeric, errors="coerce").astype("float32")
    result: pd.DataFrame = pd.concat([frame[["time", "station_id"]], values], axis=1)
    return result


def fetch_window(portal: Portal, station_id: str, start: date, stop: date) -> pd.DataFrame:
    """Hourly readings from ``start`` up to, not including, ``stop``."""
    try:
        reply = portal.post(
            "StationDataDownloadNewData",
            {
                "StationIds": station_id,
                "Parameters": list(PARAMETERS),
                "DataPeriods": HOURLY,
                "StartDateTime": start.strftime("%d.%m.%Y 00:00"),
                "EndDateTime": stop.strftime("%d.%m.%Y 00:00"),
            },
        )
    except RuntimeError:
        # The portal refuses periods in which a station had not started or had
        # closed; that is an empty period, not a failure.
        log.warning("stations: no data for %s from %s", station_id, start)
        return readings_frame([], station_id)
    return readings_frame(reply.get("Data") or [], station_id)


def fetch_year(portal: Portal, station_id: str, year: int, end: date) -> pd.DataFrame:
    return fetch_window(portal, station_id, date(year, 1, 1), min(date(year + 1, 1, 1), end))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plates", nargs="+", type=int, help="only these pilot cities")
    args = parser.parse_args(argv)

    portal = Portal()
    stations = select_stations(portal.post("StationDataDownloadNewDefaults", {"DataBank": "true"}))
    target = RAW / "stations"
    target.mkdir(parents=True, exist_ok=True)
    stations.to_csv(target / "stations.csv", index=False, lineterminator="\n")
    log.info("stations: %d within %d km of the six capitals", len(stations), RADIUS_KM)

    today = date.today()
    wanted = stations if not args.plates else stations[stations["plate"].isin(args.plates)]
    for row in wanted.itertuples(index=False):
        folder = target / f"{row.plate:02d}"
        folder.mkdir(exist_ok=True)
        for year in range(PERIOD_START.year, today.year + 1):
            path = folder / f"{row.station_id}_{year}.parquet"
            if path.exists() and year < today.year:
                continue
            frame = fetch_year(portal, str(row.station_id), year, today)
            frame.to_parquet(path, index=False)
            log.info("stations: %s %d, %d hours", row.name, year, len(frame))
            time.sleep(PAUSE_S)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    main()
