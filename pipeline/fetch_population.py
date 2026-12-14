"""D7 — Province population from TÜİK's Population Statistics Portal.

The portal (nip.tuik.gov.tr) serves the address-based population register
(ADNKS) by province and year. The table is published as HTML, so each
province's table is parsed into rows of year, total, male and female.

Output: data/raw/tuik/population_provinces.csv
"""

import html
import logging
import re

import pandas as pd

from pipeline import http
from pipeline.config import RAW
from pipeline.provinces import PROVINCES, try_plate_for

log = logging.getLogger(__name__)

PORTAL = "https://nip.tuik.gov.tr"
PAGE = "CinsiyeteGoreNufus"
OUTPUT = RAW / "tuik" / "population_provinces.csv"

_OPTION = re.compile(r'<option value="([^"]+)"')
_ROW = re.compile(r"<tr>\s*(.*?)\s*</tr>", re.S)
_CELL = re.compile(r"<td>(.*?)</td>", re.S)


def _province_options() -> list[str]:
    page = http.post(f"{PORTAL}/Home/{PAGE}", data={}).decode("utf-8")
    values = [html.unescape(value) for value in _OPTION.findall(page)]
    return sorted({value for value in values if try_plate_for(value) is not None})


def _to_int(text: str) -> int:
    return int(text.replace(".", "").strip())


def parse_table(fragment: str) -> list[dict[str, object]]:
    rows = []
    for row in _ROW.findall(fragment):
        cells = [html.unescape(cell).strip() for cell in _CELL.findall(row)]
        if len(cells) != 5 or not cells[0].isdigit():
            continue
        year, name, total, male, female = cells
        rows.append(
            {
                "year": int(year),
                "name": name,
                "population": _to_int(total),
                "male": _to_int(male),
                "female": _to_int(female),
            }
        )
    return rows


def fetch() -> pd.DataFrame:
    options = _province_options()
    log.info("population: %d provinces offered by the portal", len(options))
    rows: list[dict[str, object]] = []
    for value in options:
        fragment = http.post(
            f"{PORTAL}/Home/GetInformation",
            data={"status": 1, "name": PAGE, "value": value},
            pause=0.5,
        ).decode("utf-8")
        plate = try_plate_for(value)
        for row in parse_table(fragment):
            row["plate"] = plate
            rows.append(row)

    frame = pd.DataFrame(rows)
    missing = {province.plate for province in PROVINCES} - set(frame["plate"])
    if missing:
        raise RuntimeError(f"population: no rows for plates {sorted(missing)}")
    frame = frame[["plate", "year", "population", "male", "female"]]
    return frame.sort_values(["plate", "year"]).reset_index(drop=True)


def main() -> None:
    frame = fetch()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(OUTPUT, index=False)
    log.info("population: %d rows, years %d-%d", len(frame), frame.year.min(), frame.year.max())


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
