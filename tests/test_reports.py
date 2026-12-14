import json
from datetime import date
from pathlib import Path

import pytest

from api.reports.builder import (
    SECTIONS,
    TEMPLATES,
    display,
    long_date,
    number,
    paragraphs,
    percent,
    slug,
)


def _keys(tree: dict[str, object], prefix: str = "") -> set[str]:
    out: set[str] = set()
    for key, value in tree.items():
        out.add(prefix + key)
        if isinstance(value, dict):
            out |= _keys(value, f"{prefix}{key}.")
    return out


def test_both_languages_have_every_template_and_label() -> None:
    for section in SECTIONS:
        assert (TEMPLATES / "tr" / f"{section}.j2").exists()
        assert (TEMPLATES / "en" / f"{section}.j2").exists()
    tr = json.loads((TEMPLATES / "tr" / "labels.json").read_text("utf-8"))
    en = json.loads((TEMPLATES / "en" / "labels.json").read_text("utf-8"))
    assert _keys(tr) == _keys(en)


@pytest.mark.parametrize(
    ("lang", "expected"),
    [
        ("tr", ["12.345,7", "%35", "14 Aralık 2026"]),
        ("en", ["12,345.7", "35%", "14 December 2026"]),
    ],
)
def test_numbers_and_dates_follow_the_language(lang: str, expected: list[str]) -> None:
    assert [number(12345.67, 1, lang), percent(35, lang), long_date(date(2026, 12, 14), lang)] == (
        expected
    )


def test_display_uses_units_and_converts_shares_and_seconds() -> None:
    assert display("good_aqi_day_share", 0.41, "tr") == "%41"
    assert display("travel_time_10km_s", 1263, "en") == "21.1 min"
    assert display("anomaly_days_90d", 1, "en") == "1 day"
    assert display("pm2_5_mean", None, "en") == "–"


def test_paragraphs_split_on_blank_lines_only() -> None:
    assert paragraphs("one\ntwo\n\n  three  \n\n\n") == ["one two", "three"]


def test_slug_folds_turkish_letters() -> None:
    assert slug("İstanbul") == "istanbul"
    assert slug("Eskişehir") == "eskisehir"


def test_fonts_ship_with_their_licence() -> None:
    fonts = Path(TEMPLATES).parent / "fonts"
    assert {p.name for p in fonts.iterdir()} >= {
        "Inter-Regular.ttf",
        "Inter-SemiBold.ttf",
        "OFL.txt",
    }
