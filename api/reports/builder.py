"""Rule-based smart city report.

The report joins the four modules - places and indicators, the liveability
profile, unusual days and the forecast - into one document. Every sentence
comes from a Jinja template in ``templates/{tr,en}/`` filled with numbers from
the database; no language model is involved. The same structured result feeds
the web page and the PDF.
"""

import json
import re
from collections import Counter
from datetime import date, datetime
from functools import cache
from pathlib import Path
from typing import Any

import jinja2
import pandas as pd
from sqlalchemy import Connection, text

from api.db import fetch_all, fetch_one
from api.liveability import DIMENSIONS, SPECS, Profile, load_inputs, score
from pipeline.config import PILOT_PLATES

TEMPLATES = Path(__file__).parent / "templates"
SECTIONS = ("summary", "profile", "strengths", "environment", "forecast", "sources")
LANGS = ("tr", "en")
# Template folders by language, so no path is ever built from a request value.
TEMPLATE_DIRS = {"tr": TEMPLATES / "tr", "en": TEMPLATES / "en"}


@cache
def labels(lang: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((TEMPLATE_DIRS[lang] / "labels.json").read_text("utf-8"))
    return data


def cell(frame: pd.DataFrame, row: int, column: str) -> float | None:
    """One numeric cell, or None when it is missing."""
    value: Any = frame.loc[row, column]
    return None if pd.isna(value) else float(value)


def number(value: float | None, digits: int = 1, lang: str = "en") -> str:
    if value is None or pd.isna(value):
        return "–"
    text_ = f"{value:,.{digits}f}"
    if lang == "tr":
        text_ = text_.replace(",", "_").replace(".", ",").replace("_", ".")
    return text_


def percent(value: float | None, lang: str, digits: int = 0) -> str:
    """35 -> "%35" in Turkish and "35%" in English."""
    if value is None or pd.isna(value):
        return "–"
    shown = number(value, digits, lang)
    return f"%{shown}" if lang == "tr" else f"{shown}%"


def long_date(day: date, lang: str) -> str:
    month = labels(lang)["months"][day.month - 1]
    return f"{day.day} {month} {day.year}"


@cache
def environment(lang: str) -> jinja2.Environment:
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(TEMPLATE_DIRS[lang]),
        undefined=jinja2.StrictUndefined,
        # The .j2 templates produce plain text, not HTML: React escapes it on the
        # page and the PDF writer escapes it for ReportLab. HTML-escaping here would
        # show "&#34;". An .html template added later would be escaped.
        autoescape=jinja2.select_autoescape(["html", "htm", "xml"], default=False),
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=False,
    )
    env.filters["num"] = lambda v, d=1: number(v, d, lang)
    env.filters["pct"] = lambda v, d=0: percent(v, lang, d)
    env.filters["day"] = lambda d: long_date(d, lang)
    return env


def paragraphs(rendered: str) -> list[str]:
    """Blank lines separate paragraphs; other line breaks are spaces."""
    blocks = re.split(r"\n\s*\n", rendered.strip())
    return [re.sub(r"\s+", " ", b).strip() for b in blocks if b.strip()]


def display(indicator: str, value: float | None, lang: str) -> str:
    """An indicator value with its unit, as the reader expects to see it."""
    if value is None or pd.isna(value):
        return "–"
    unit = labels(lang)["units"].get(indicator)
    if indicator in ("good_aqi_day_share",):
        return percent(value * 100, lang)
    if indicator in ("congestion_pct", "forecast_change_pct"):
        return percent(value, lang, 1)
    if indicator == "travel_time_10km_s":
        return f"{number(value / 60, 1, lang)} {unit}"
    if indicator == "anomaly_days_90d":
        unit = "day" if lang == "en" and round(value) == 1 else unit
        return f"{number(value, 0, lang)} {unit}"
    digits = 1 if abs(value) >= 1 else 2
    return f"{number(value, digits, lang)} {unit}" if unit else number(value, digits, lang)


def rank(values: pd.Series, plate: int) -> tuple[int, int]:
    """1-based position of ``plate`` (highest first) among provinces with a value."""
    present = values.dropna()
    return int((present > present[plate]).sum()) + 1, len(present)


def aqi_band(aqi: float) -> str:
    for limit, band in ((20, "good"), (40, "moderate"), (60, "sensitive"), (80, "unhealthy")):
        if aqi <= limit:
            return band
    return "very-unhealthy"


def _profile_context(plate: int, profile: Profile, raw: pd.DataFrame, lang: str) -> dict[str, Any]:
    lab = labels(lang)
    dims = []
    for key in profile.dimensions.columns:
        values = profile.dimensions[key]
        if pd.isna(values.get(plate)):
            continue
        position, of = rank(values, plate)
        pilot_only = all(s.pilot_only for s in DIMENSIONS[key])
        dims.append(
            {
                "key": key,
                "label": lab["dimensions"][key],
                "score": float(values[plate]),
                "better_than": cell(profile.percentiles, plate, key),
                "rank": position,
                "of": of,
                "scope": lab["scope"]["pilot" if pilot_only else "national"],
            }
        )
    ordered = sorted(dims, key=lambda d: d["score"], reverse=True)

    def indicator(name: str) -> dict[str, Any]:
        spec = SPECS[name]
        peers = raw[name]
        if spec.pilot_only:
            peers = peers[peers.index.isin(PILOT_PLATES)]
        return {
            "key": name,
            "label": lab["indicators"][name],
            "value": display(name, cell(raw, plate, name), lang),
            "mean": display(name, float(peers.mean()), lang),
            "score": cell(profile.indicators, plate, name),
            "better_than": cell(profile.indicator_percentiles, plate, name),
            "scope": lab["scope"]["pilot" if spec.pilot_only else "national"],
        }

    # Strengths and weaknesses by position among peers, not by scaled score:
    # the position does not depend on how skewed an indicator is.
    own = pd.Series(profile.indicator_percentiles.loc[plate]).dropna().sort_values(ascending=False)
    overall_rank, overall_of = rank(profile.overall, plate)
    return {
        "overall": float(profile.overall[plate]),
        "overall_rank": overall_rank,
        "overall_of": overall_of,
        "overall_better_than": cell(profile.percentiles, plate, "overall"),
        "dimensions": dims,
        "best": ordered[0],
        "worst": ordered[-1],
        "strengths": [indicator(n) for n in own.index[:2]],
        "weaknesses": [indicator(n) for n in own.index[::-1][:2]],
        "uses_life_index": "life_index_health" in profile.indicators,
    }


def _anomaly_context(conn: Connection, plate: int, today: date, lang: str) -> dict[str, Any]:
    rows = fetch_all(
        conn,
        text(
            """
            SELECT date, cause FROM anomalies
            WHERE plate = :plate AND method = 'dbscan' AND date > CAST(:today AS date) - 90
            ORDER BY date DESC
            """
        ),
        {"plate": plate, "today": today},
    )
    causes = labels(lang)["causes"]
    counter: Counter[str] = Counter()
    days = []
    for row in rows:
        parts = [p.strip() for p in (row["cause"] or "unexplained").split(",") if p.strip()]
        counter.update(parts)
        days.append({"date": row["date"], "causes": ", ".join(causes.get(p, p) for p in parts)})
    top = counter.most_common(1)
    return {
        # The pilots are scanned on their stations, the other provinces on CAMS.
        "source": "station" if plate in PILOT_PLATES else "model",
        "count": len(days),
        "days": days,
        "recent": days[:5],
        "top_cause": causes.get(top[0][0], top[0][0]) if top else None,
        "top_cause_days": top[0][1] if top else 0,
    }


def _forecast_context(conn: Connection, plate: int) -> dict[str, Any] | None:
    latest = fetch_one(
        conn,
        text(
            """
            SELECT kind, origin_date FROM forecasts
            WHERE plate = :plate AND target = 'pm2_5' AND model = 'random_forest'
              AND (kind = 'live' OR horizon = 7)
            ORDER BY kind = 'live' DESC, origin_date DESC LIMIT 1
            """
        ),
        {"plate": plate},
    )
    if latest is None:
        return None
    points = fetch_all(
        conn,
        text(
            """
            SELECT horizon, target_date, value, low, high FROM forecasts
            WHERE plate = :plate AND target = 'pm2_5' AND model = 'random_forest'
              AND kind = :kind AND origin_date = :origin ORDER BY horizon
            """
        ),
        {"plate": plate, **{"kind": latest["kind"], "origin": latest["origin_date"]}},
    )
    origin: date = latest["origin_date"]
    past = fetch_all(
        conn,
        text(
            """
            SELECT date, pm2_5 FROM air_quality_daily
            WHERE plate = :plate AND source = 'model' AND date BETWEEN :start AND :origin
            ORDER BY date
            """
        ),
        {"plate": plate, "start": origin - pd.Timedelta(days=29), "origin": origin},
    )
    errors = fetch_one(
        conn,
        text(
            """
            SELECT avg(abs(f.value - a.pm2_5)) FILTER (WHERE f.model = 'random_forest') AS rf,
                   avg(abs(f.value - a.pm2_5)) FILTER (WHERE f.model = 'persistence') AS persistence
            FROM forecasts f JOIN air_quality_daily a
              ON a.plate = f.plate AND a.date = f.target_date AND a.source = 'model'
            WHERE f.plate = :plate AND f.target = 'pm2_5' AND f.horizon = 1
              AND f.kind = 'backtest'
            """
        ),
        {"plate": plate},
    ) or {"rf": None, "persistence": None}
    values = [float(p["value"]) for p in points]
    past_values = [float(p["pm2_5"]) for p in past if p["pm2_5"] is not None]
    mean_ahead = sum(values) / len(values)
    mean_past = sum(past_values) / len(past_values) if past_values else None
    change = (mean_ahead / mean_past - 1) * 100 if mean_past else None
    peak = max(points, key=lambda p: float(p["value"]))
    return {
        "live": latest["kind"] == "live",
        "origin": origin,
        "points": points,
        "past": past,
        "mean_ahead": mean_ahead,
        "mean_past": mean_past,
        "change": change,
        "direction": "flat"
        if change is None or abs(change) < 5
        else ("up" if change > 0 else "down"),
        "peak": peak,
        "mae": errors["rf"],
        "persistence_mae": errors["persistence"],
    }


def build(conn: Connection, plate: int, lang: str, today: date | None = None) -> dict[str, Any]:
    """The full report for one pilot city in one language."""
    today = today or date.today()
    lab = labels(lang)
    raw, meta = load_inputs(conn, pd.Timestamp(today), sorted(PILOT_PLATES))
    profile = score(raw, sorted(PILOT_PLATES))

    city = fetch_one(
        conn,
        text(
            """
            SELECT ci.plate, ci.name, cl.label_tr, cl.label_en
            FROM cities ci LEFT JOIN latest_clusters cl USING (plate) WHERE ci.plate = :plate
            """
        ),
        {"plate": plate},
    )
    if city is None:
        raise LookupError(plate)
    similar = fetch_all(
        conn,
        text(
            """
            SELECT ci.name FROM similar_provinces s JOIN cities ci ON ci.plate = s.similar_plate
            WHERE s.plate = :plate
              AND s.run_id = (SELECT max(id) FROM model_runs WHERE task = 'clustering')
            ORDER BY s.rank LIMIT 3
            """
        ),
        {"plate": plate},
    )
    aqi = fetch_one(
        conn,
        text(
            """
            SELECT date, european_aqi FROM air_quality_daily
            WHERE plate = :plate AND source = 'model' AND european_aqi IS NOT NULL
            ORDER BY date DESC LIMIT 1
            """
        ),
        {"plate": plate},
    )
    period = fetch_one(
        conn,
        text("SELECT min(date) AS start, max(date) AS end FROM air_quality_daily WHERE plate = :p"),
        {"p": plate},
    ) or {"start": None, "end": None}

    environment_raw = {
        name: {
            "value": display(name, cell(raw, plate, name), lang),
            "mean": display(name, float(raw[name].mean()), lang),
        }
        for name in ("pm2_5_mean", "good_aqi_day_share", "green_m2_per_person")
        if name in raw
    }
    context: dict[str, Any] = {
        "city": city["name"],
        "cluster": city[f"label_{lang}"],
        "similar": [row["name"] for row in similar],
        "aqi": None
        if aqi is None
        else {
            "value": float(aqi["european_aqi"]),
            "band": lab["aq"][aqi_band(float(aqi["european_aqi"]))],
            "date": aqi["date"],
        },
        "profile": _profile_context(plate, profile, raw, lang),
        "anomalies": _anomaly_context(conn, plate, today, lang),
        "forecast": _forecast_context(conn, plate),
        "air": environment_raw,
        "today": today,
    }

    env = environment(lang)
    sections = [
        {
            "id": section,
            "title": lab["sections"][section],
            "paragraphs": paragraphs(env.get_template(f"{section}.j2").render(**context)),
        }
        for section in SECTIONS
    ]

    used = [name for name in SPECS if name in profile.indicators]
    sources = [
        {
            "indicator": name,
            "label": lab["indicators"][name],
            "source": str(meta.loc[name, "source"]),
            "year": int(str(meta.loc[name, "year"])),
        }
        for name in used
        if name in meta.index
    ]
    forecast = context["forecast"]
    return {
        "plate": plate,
        "name": city["name"],
        "lang": lang,
        "title": lab["title"],
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "data_period": {"start": period["start"], "end": period["end"]},
        "overall": context["profile"]["overall"],
        "overall_rank": context["profile"]["overall_rank"],
        "overall_of": context["profile"]["overall_of"],
        "cluster": context["cluster"],
        "similar": context["similar"],
        "aqi": context["aqi"],
        "dimensions": context["profile"]["dimensions"],
        "strengths": context["profile"]["strengths"],
        "weaknesses": context["profile"]["weaknesses"],
        "anomalies": context["anomalies"]["days"],
        "forecast": None
        if forecast is None
        else {
            "live": forecast["live"],
            "origin": forecast["origin"],
            "points": forecast["points"],
            "past": forecast["past"],
            "mae": forecast["mae"],
        },
        "sections": sections,
        "sources": sources,
    }


def scores_table(conn: Connection, today: date | None = None) -> list[dict[str, Any]]:
    """Dimension and overall scores of all 81 provinces, for ranking and reweighting."""
    today = today or date.today()
    raw, _ = load_inputs(conn, pd.Timestamp(today), sorted(PILOT_PLATES))
    profile = score(raw, sorted(PILOT_PLATES))
    names = {
        row["plate"]: row["name"] for row in fetch_all(conn, text("SELECT plate, name FROM cities"))
    }
    out = []
    for plate in profile.dimensions.index:
        dims = profile.dimensions.loc[plate]
        out.append(
            {
                "plate": int(plate),
                "name": names.get(int(plate), str(plate)),
                "overall": float(profile.overall[plate]),
                **{
                    k: (None if k not in dims or pd.isna(dims[k]) else float(dims[k]))
                    for k in DIMENSIONS
                },
            }
        )
    return sorted(out, key=lambda r: r["overall"], reverse=True)


ASCII = str.maketrans("çğıöşüÇĞİÖŞÜâîû", "cgiosuCGIOSUaiu")


def slug(name: str) -> str:
    """İstanbul -> istanbul, for file names."""
    return re.sub(r"[^a-z0-9]+", "-", name.translate(ASCII).lower()).strip("-")
