"""D9 — Short Turkish and English introductions for each pilot city.

The Wikipedia REST summary endpoint returns the lead paragraph of an article
with its canonical URL, which the explore page shows with a link back, as
CC BY-SA requires.

Output: data/raw/wikipedia/summaries.json
"""

import json
import logging
from urllib.parse import quote

from pipeline import http
from pipeline.config import PILOT_CITIES, RAW

log = logging.getLogger(__name__)

OUTPUT = RAW / "wikipedia" / "summaries.json"

# Article titles where the plain city name would land on a disambiguation page
# or on the province rather than the city.
TITLES: dict[str, dict[str, str]] = {
    "istanbul": {"tr": "İstanbul", "en": "Istanbul"},
    "ankara": {"tr": "Ankara", "en": "Ankara"},
    "izmir": {"tr": "İzmir", "en": "İzmir"},
    "bursa": {"tr": "Bursa", "en": "Bursa"},
    "antalya": {"tr": "Antalya", "en": "Antalya"},
    "eskisehir": {"tr": "Eskişehir", "en": "Eskişehir"},
}


def summary(lang: str, title: str) -> dict[str, str]:
    url = f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{quote(title, safe='')}"
    payload = http.get_json(url)
    if payload.get("type") == "disambiguation":
        raise RuntimeError(f"{lang}:{title} is a disambiguation page")
    return {
        "title": payload["title"],
        "extract": payload["extract"],
        "url": payload["content_urls"]["desktop"]["page"],
        "revision": payload.get("revision", ""),
        "licence": "CC BY-SA 4.0",
    }


def main() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    result: dict[str, dict[str, object]] = {}
    for city in PILOT_CITIES:
        titles = TITLES[city.slug]
        result[city.slug] = {"plate": city.plate} | {
            lang: summary(lang, title) for lang, title in titles.items()
        }
        log.info("wikipedia: %s", city.slug)
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
