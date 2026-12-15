"""D9 — Short Turkish and English introductions for each provincial capital.

The Wikipedia REST summary endpoint returns the lead paragraph of an article
with its canonical URL, which the explore page shows with a link back, as
CC BY-SA requires.

Output: data/raw/wikipedia/summaries.json
"""

import json
import logging
from urllib.parse import quote

import requests

from pipeline import http
from pipeline.config import RAW
from pipeline.provinces import PROVINCES, slug

log = logging.getLogger(__name__)

OUTPUT = RAW / "wikipedia" / "summaries.json"

# Article titles where the plain city name would land on a disambiguation page
# or on the province rather than the city. Other capitals try the plain name,
# then "<name>, Turkey" (English) when the plain name is ambiguous.
TITLES: dict[str, dict[str, str]] = {
    "istanbul": {"tr": "İstanbul", "en": "Istanbul"},
    "ankara": {"tr": "Ankara", "en": "Ankara"},
    "izmir": {"tr": "İzmir", "en": "İzmir"},
    "bursa": {"tr": "Bursa", "en": "Bursa"},
    "antalya": {"tr": "Antalya", "en": "Antalya"},
    "eskisehir": {"tr": "Eskişehir", "en": "Eskişehir"},
    # Capitals whose name differs from the province.
    "hatay": {"tr": "Antakya", "en": "Antakya"},
    "kocaeli": {"tr": "İzmit", "en": "İzmit"},
    "sakarya": {"tr": "Adapazarı", "en": "Adapazarı"},
    # Plain names that are disambiguation pages.
    "ordu": {"tr": "Ordu (şehir)", "en": "Ordu"},
    "tokat": {"tr": "Tokat (şehir)", "en": "Tokat"},
    "hakkari": {"tr": "Hakkâri", "en": "Hakkâri (city)"},
    "sinop": {"tr": "Sinop", "en": "Sinop, Turkey"},
}


def summary(lang: str, title: str) -> dict[str, str]:
    url = f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{quote(title, safe='')}"
    payload = http.get_json(url)
    if payload.get("type") == "disambiguation":
        raise RuntimeError(f"{lang}:{title} is a disambiguation page")
    # A place article carries coordinates (Turkish city articles often do not,
    # but they say "şehir"); "Batman" or "Van" in English without them is some
    # other subject, and the next candidate title is tried.
    is_city = lang == "tr" and any(w in payload.get("extract", "") for w in ("şehir", "şehr"))
    if "coordinates" not in payload and not is_city:
        raise RuntimeError(f"{lang}:{title} is not a place")
    return {
        "title": payload["title"],
        "extract": payload["extract"],
        "url": payload["content_urls"]["desktop"]["page"],
        "revision": payload.get("revision", ""),
        "licence": "CC BY-SA 4.0",
    }


def candidates(name: str, lang: str) -> list[str]:
    return [name] if lang == "tr" else [name, f"{name}, Turkey"]


def first_summary(lang: str, titles: list[str]) -> dict[str, str] | None:
    for title in titles:
        try:
            return summary(lang, title)
        except (RuntimeError, requests.HTTPError) as error:
            log.info("wikipedia: %s:%s skipped (%s)", lang, title, error)
    return None


def main() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    result: dict[str, dict[str, object]] = {}
    for province in PROVINCES:
        key = slug(province.name)
        entry: dict[str, object] = {"plate": province.plate}
        for lang in ("tr", "en"):
            titles = [TITLES[key][lang]] if key in TITLES else candidates(province.name, lang)
            text = first_summary(lang, titles)
            if text is not None:
                entry[lang] = text
        result[key] = entry
        log.info("wikipedia: %s", key)
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
