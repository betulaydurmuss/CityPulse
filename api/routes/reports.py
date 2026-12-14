"""Smart city report (web and PDF) and the liveability scores behind it."""

from datetime import date
from typing import Any

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from api.db import Db
from api.params import Lang, Plate, pilot
from api.reports import builder, pdf
from api.security import limiter

# Rendering a PDF costs about a second of CPU, so it has its own, lower limit.
PDF_LIMIT = "10/minute"

router = APIRouter(prefix="/api", tags=["reports"])


class ReportSection(BaseModel):
    id: str
    title: str
    paragraphs: list[str]


class ReportDimension(BaseModel):
    key: str
    label: str
    score: float
    better_than: float
    rank: int
    of: int
    scope: str


class ReportIndicator(BaseModel):
    key: str
    label: str
    value: str
    mean: str
    score: float
    better_than: float
    scope: str


class ReportAqi(BaseModel):
    value: float
    band: str
    date: date


class ReportAnomaly(BaseModel):
    date: date
    causes: str


class ReportForecastPoint(BaseModel):
    horizon: int
    target_date: date
    value: float
    low: float | None
    high: float | None


class ReportPastDay(BaseModel):
    date: date
    pm2_5: float | None


class ReportForecast(BaseModel):
    live: bool
    origin: date
    points: list[ReportForecastPoint]
    past: list[ReportPastDay]
    mae: float | None


class ReportSource(BaseModel):
    indicator: str
    label: str
    source: str
    year: int


class Period(BaseModel):
    start: date | None
    end: date | None


class Report(BaseModel):
    plate: int
    name: str
    lang: str
    title: str
    generated_at: str
    data_period: Period
    overall: float
    overall_rank: int
    overall_of: int
    cluster: str | None
    similar: list[str]
    aqi: ReportAqi | None
    dimensions: list[ReportDimension]
    strengths: list[ReportIndicator]
    weaknesses: list[ReportIndicator]
    anomalies: list[ReportAnomaly]
    forecast: ReportForecast | None
    sections: list[ReportSection]
    sources: list[ReportSource]


def _build(db: Db, plate: int, lang: str) -> dict[str, Any]:
    pilot(plate)
    try:
        return builder.build(db, plate, lang)
    except LookupError:
        raise HTTPException(404, "unknown province") from None


@router.get("/cities/{plate}/report", response_model=Report)
def report(plate: Plate, db: Db, lang: Lang = "tr") -> dict[str, Any]:
    """The smart city report of a pilot city: liveability profile, strengths and
    weaknesses, unusual days and the 7-day forecast, written from rule-based
    templates. Every number is listed with its source and year."""
    return _build(db, plate, lang)


@router.get(
    "/cities/{plate}/report.pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
@limiter.limit(PDF_LIMIT)
def report_pdf(request: Request, plate: Plate, db: Db, lang: Lang = "tr") -> Response:
    """The same report as an A4 PDF."""
    data = _build(db, plate, lang)
    slug = builder.slug(data["name"])
    return Response(
        pdf.render(data),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="citypulse-{slug}-{lang}.pdf"'},
    )


class ProvinceScore(BaseModel):
    plate: int
    name: str
    overall: float
    amenities: float | None
    transport: float | None
    environment: float | None
    social: float | None
    trend: float | None


@router.get("/liveability", response_model=list[ProvinceScore])
def liveability(db: Db) -> list[dict[str, Any]]:
    """Five dimension scores (0-100) and the equal-weight overall score for all
    81 provinces, best first. Transport traffic and the trend dimension exist
    for the six pilots only; elsewhere the overall score uses what is present."""
    return builder.scores_table(db)
