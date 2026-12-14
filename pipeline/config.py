"""Paths, study period and pilot cities shared by every pipeline step."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = DATA / "raw"
INTERIM = DATA / "interim"
PROCESSED = DATA / "processed"
MANUAL = DATA / "manual"
CACHE = DATA / "cache"
REPORTS = ROOT / "reports"
MODELS = ROOT / "models"

# Common period for every time series analysis.
PERIOD_START = date(2023, 1, 1)
PERIOD_END = date(2026, 11, 30)

# Reference year for province-level cross-sectional features (clustering).
CROSS_SECTION_YEAR = 2025


@dataclass(frozen=True)
class PilotCity:
    plate: int
    slug: str
    name: str


PILOT_CITIES: tuple[PilotCity, ...] = (
    PilotCity(34, "istanbul", "İstanbul"),
    PilotCity(6, "ankara", "Ankara"),
    PilotCity(35, "izmir", "İzmir"),
    PilotCity(16, "bursa", "Bursa"),
    PilotCity(7, "antalya", "Antalya"),
    PilotCity(26, "eskisehir", "Eskişehir"),
)

PILOT_PLATES = frozenset(city.plate for city in PILOT_CITIES)
