"""PDF version of the smart city report: A4 portrait, brand colours and fonts.

Built with ReportLab from the same structure the web page shows, so the two
never disagree. Charts are drawn as vectors: a radar of the five dimensions and
the last 30 days next to the 7-day forecast with its 10-90% band.
"""

import math
from datetime import date, datetime
from functools import cache
from io import BytesIO
from pathlib import Path
from typing import Any, Literal
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing, Line, Polygon, PolyLine, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.doctemplate import BaseDocTemplate

from api.reports.builder import labels, long_date, number

FONTS = Path(__file__).parent / "fonts"

CORAL = colors.HexColor("#ff5a4e")
TEAL = colors.HexColor("#0f766e")
TEAL_SOFT = colors.HexColor("#cfe5e3")
INK = colors.HexColor("#1b2430")
MUTED = colors.HexColor("#5b6673")
BORDER = colors.HexColor("#dde2e6")
SUNKEN = colors.HexColor("#eef1f3")

PAGE_W, PAGE_H = A4
Anchor = Literal["start", "middle", "end"]
MARGIN = 18 * mm
WIDTH = PAGE_W - 2 * MARGIN


@cache
def _register_fonts() -> None:
    pdfmetrics.registerFont(TTFont("Inter", str(FONTS / "Inter-Regular.ttf")))
    pdfmetrics.registerFont(TTFont("Inter-SemiBold", str(FONTS / "Inter-SemiBold.ttf")))
    pdfmetrics.registerFontFamily("Inter", normal="Inter", bold="Inter-SemiBold")


def _styles() -> dict[str, ParagraphStyle]:
    base = ParagraphStyle(
        "body", fontName="Inter", fontSize=9.2, leading=12.6, textColor=INK, spaceAfter=2.5
    )
    return {
        "body": base,
        "muted": ParagraphStyle("muted", parent=base, textColor=MUTED, fontSize=8.5, leading=11),
        "h1": ParagraphStyle(
            "h1", parent=base, fontName="Inter-SemiBold", fontSize=20, leading=24, spaceAfter=2
        ),
        "h2": ParagraphStyle(
            "h2",
            parent=base,
            fontName="Inter-SemiBold",
            fontSize=12.5,
            leading=16,
            spaceBefore=10,
            spaceAfter=4,
        ),
        "kicker": ParagraphStyle(
            "kicker", parent=base, fontName="Inter-SemiBold", fontSize=8, textColor=CORAL
        ),
        "big": ParagraphStyle(
            "big",
            parent=base,
            fontName="Inter-SemiBold",
            fontSize=26,
            leading=28,
            alignment=TA_LEFT,
        ),
    }


def _p(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(text), style)


def radar(dimensions: list[dict[str, Any]], size: float = 62 * mm) -> Drawing:
    """Five-axis radar of the dimension scores, 0-100, with rings every 25."""
    drawing = Drawing(size * 1.45, size)
    cx, cy, r = size * 0.725, size / 2, size * 0.33
    n = len(dimensions)

    def point(i: int, value: float) -> tuple[float, float]:
        angle = math.pi / 2 - 2 * math.pi * i / n
        return cx + r * value / 100 * math.cos(angle), cy + r * value / 100 * math.sin(angle)

    for ring in (25, 50, 75, 100):
        pts = [c for i in range(n) for c in point(i, ring)]
        drawing.add(Polygon(pts, strokeColor=BORDER, strokeWidth=0.5, fillColor=None))
    for i, d in enumerate(dimensions):
        x, y = point(i, 100)
        drawing.add(Line(cx, cy, x, y, strokeColor=BORDER, strokeWidth=0.5))
        lx, ly = point(i, 122)
        anchor: Anchor = "middle" if abs(lx - cx) < 4 else ("start" if lx > cx else "end")
        drawing.add(
            String(
                lx,
                ly - 3,
                f"{d['label']} {number(d['score'], 0)}",
                fontName="Inter",
                fontSize=7.5,
                fillColor=INK,
                textAnchor=anchor,
            )
        )
    shape = [c for i, d in enumerate(dimensions) for c in point(i, max(d["score"], 2))]
    drawing.add(
        Polygon(shape, strokeColor=TEAL, strokeWidth=1.5, fillColor=TEAL_SOFT, fillOpacity=0.6)
    )
    return drawing


def forecast_chart(forecast: dict[str, Any], lang: str, width: float = WIDTH) -> Drawing:
    """The last 30 days (ink) and the 7-day forecast (teal) with its band."""
    height = 46 * mm
    drawing = Drawing(width, height)
    past = [(p["date"], float(p["pm2_5"])) for p in forecast["past"] if p["pm2_5"] is not None]
    ahead = forecast["points"]
    days: list[date] = [d for d, _ in past] + [p["target_date"] for p in ahead]
    if not days:
        return drawing
    values = [v for _, v in past] + [float(p["high"] or p["value"]) for p in ahead]
    top = max(10.0, math.ceil(max(values) / 10) * 10)
    left, right, bottom, top_y = 26.0, width - 6, 18.0, height - 8
    first = days[0]
    span = max(1, (days[-1] - first).days)

    def xy(day: date, value: float) -> tuple[float, float]:
        x = left + (day - first).days / span * (right - left)
        return x, bottom + value / top * (top_y - bottom)

    for tick in range(0, int(top) + 1, int(top // 4) or 1):
        _, y = xy(first, tick)
        drawing.add(Line(left, y, right, y, strokeColor=SUNKEN, strokeWidth=0.5))
        drawing.add(
            String(
                left - 4,
                y - 2.5,
                str(tick),
                fontName="Inter",
                fontSize=7,
                fillColor=MUTED,
                textAnchor="end",
            )
        )
    marks: list[tuple[date, Anchor]] = [(days[0], "start"), (days[-1], "end")]
    if past:
        marks.insert(1, (past[-1][0], "middle"))
    for day, anchor in marks:
        x, _ = xy(day, 0)
        drawing.add(
            String(
                x,
                5,
                long_date(day, lang)[:-5],
                fontName="Inter",
                fontSize=7,
                fillColor=MUTED,
                textAnchor=anchor,
            )
        )
    band_low = [
        xy(p["target_date"], float(p["low"] if p["low"] is not None else p["value"])) for p in ahead
    ]
    band_high = [
        xy(p["target_date"], float(p["high"] if p["high"] is not None else p["value"]))
        for p in ahead
    ]
    band = [c for pt in band_high + band_low[::-1] for c in pt]
    drawing.add(Polygon(band, fillColor=TEAL_SOFT, strokeColor=None, fillOpacity=0.7))
    if past:
        drawing.add(
            PolyLine([c for d, v in past for c in xy(d, v)], strokeColor=INK, strokeWidth=1)
        )
    drawing.add(
        PolyLine(
            [c for p in ahead for c in xy(p["target_date"], float(p["value"]))],
            strokeColor=TEAL,
            strokeWidth=1.6,
        )
    )
    lab = labels(lang)["table"]
    legend = [(INK, lab["actual"]), (TEAL, lab["forecast"]), (TEAL_SOFT, lab["range"])]
    x = left + 4
    for colour, name in legend:
        drawing.add(Line(x, top_y + 2, x + 10, top_y + 2, strokeColor=colour, strokeWidth=3))
        drawing.add(String(x + 13, top_y - 0.5, name, fontName="Inter", fontSize=7, fillColor=INK))
        x += 18 + pdfmetrics.stringWidth(name, "Inter", 7)
    return drawing


def _table(rows: list[list[Any]], widths: list[float], header: bool = True) -> Table:
    table = Table(rows, colWidths=widths, hAlign="LEFT")
    style: list[Any] = [
        ("FONT", (0, 0), (-1, -1), "Inter", 8.5),
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 1.6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.6),
    ]
    if header:
        style += [
            ("FONT", (0, 0), (-1, 0), "Inter-SemiBold", 8.5),
            ("TEXTCOLOR", (0, 0), (-1, 0), MUTED),
        ]
    table.setStyle(TableStyle(style))
    return table


def render(report: dict[str, Any]) -> bytes:
    """The report as PDF bytes."""
    _register_fonts()
    lang = report["lang"]
    lab = labels(lang)
    tab = lab["table"]
    st = _styles()
    sections = {s["id"]: s for s in report["sections"]}

    generated = datetime.fromisoformat(report["generated_at"]).date()
    period = report["data_period"]
    period_text = (
        f"{long_date(period['start'], lang)} – {long_date(period['end'], lang)}"
        if period["start"] and period["end"]
        else "–"
    )
    footer = lab["footer"].format(generated=long_date(generated, lang), period=period_text)

    def on_page(canvas: Any, doc: BaseDocTemplate) -> None:
        canvas.saveState()
        canvas.setStrokeColor(BORDER)
        canvas.line(MARGIN, 14 * mm, PAGE_W - MARGIN, 14 * mm)
        canvas.setFont("Inter", 7)
        canvas.setFillColor(MUTED)
        canvas.drawString(MARGIN, 10 * mm, footer)
        canvas.drawString(MARGIN, 6.5 * mm, lab["footer_note"])
        canvas.drawRightString(PAGE_W - MARGIN, 10 * mm, f"{lab['page']} {doc.page}")
        canvas.restoreState()

    story: list[Any] = [
        _p("CITYPULSE", st["kicker"]),
        _p(f"{lab['title']}: {report['name']}", st["h1"]),
        Spacer(1, 4),
    ]

    aqi = report["aqi"]
    summary_rows = [
        [
            _p(tab["overall"], st["muted"]),
            _p(tab["cluster"], st["muted"]),
            _p(tab["aqi"], st["muted"]),
        ],
        [
            _p(f"{number(report['overall'], 0)} / 100", st["big"]),
            _p(report["cluster"] or "–", st["body"]),
            _p("–" if aqi is None else f"{number(aqi['value'], 0)} ({aqi['band']})", st["body"]),
        ],
        [
            _p(f"{report['overall_rank']} / {report['overall_of']}", st["muted"]),
            _p(f"{tab['similar']}: {', '.join(report['similar'])}", st["muted"]),
            _p("" if aqi is None else long_date(aqi["date"], lang), st["muted"]),
        ],
    ]
    box = Table(summary_rows, colWidths=[WIDTH * 0.28, WIDTH * 0.44, WIDTH * 0.28])
    box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), SUNKEN),
                ("LINEBEFORE", (0, 0), (0, -1), 3, CORAL),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story += [box]

    def section(key: str, extra: list[Any] | None = None) -> None:
        sec = sections[key]
        body: list[Any] = [_p(sec["title"], st["h2"])] + [
            _p(t, st["body"]) for t in sec["paragraphs"]
        ]
        story.append(KeepTogether(body[:3]))
        story.extend(body[3:])
        story.extend(extra or [])

    section("summary")

    dims = report["dimensions"]
    dim_rows = [[tab["dimension"], tab["score"], tab["rank"]]] + [
        [d["label"], number(d["score"], 0), f"{d['rank']} / {d['of']}"] for d in dims
    ]
    profile_block = Table(
        [[radar(dims), _table(dim_rows, [WIDTH * 0.2, WIDTH * 0.08, WIDTH * 0.12])]],
        colWidths=[WIDTH * 0.58, WIDTH * 0.42],
    )
    profile_block.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    section("profile", [Spacer(1, 4), profile_block])
    section("strengths")
    section("environment")
    forecast = report["forecast"]
    section("forecast", [Spacer(1, 4), forecast_chart(forecast, lang)] if forecast else [])

    source_rows = [[tab["indicator"], tab["source"], tab["year"]]] + [
        [_p(s["label"], st["muted"]), _p(s["source"], st["muted"]), str(s["year"])]
        for s in report["sources"]
    ]
    section(
        "sources", [Spacer(1, 4), _table(source_rows, [WIDTH * 0.55, WIDTH * 0.33, WIDTH * 0.12])]
    )

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=MARGIN,
        bottomMargin=20 * mm,
        title=f"CityPulse – {lab['title']}: {report['name']}",
        author="CityPulse",
        lang=lang,
    )
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return buffer.getvalue()
