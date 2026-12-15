"""Detect unusual air quality days per province: ``python -m ml.anomaly``.

The six pilot cities are scored on their monitoring stations; the other 75
provinces, which have no station series here, on the daily CAMS model values.

Writes ``data/processed/anomalies.parquet`` (one row per city, day and method
that flagged it, with a score and a likely cause), ``reports/anomaly_overlap.csv``
(Jaccard overlap between methods), ``reports/model_vs_station.csv`` (how far
the modelled CAMS series sits from the stations) and
``reports/model_card_anomaly.md``.
"""

import argparse
import logging
from datetime import date

import joblib
import numpy as np
import pandas as pd

from ml.anomaly.model import (
    METHODS,
    POLLUTANTS,
    CityModel,
    cause_thresholds,
    explain,
    fit_city,
    jaccard,
)
from pipeline.config import INTERIM, MODELS, PILOT_CITIES, PROCESSED, RAW, REPORTS
from pipeline.provinces import PROVINCES

log = logging.getLogger(__name__)
NAMES = {city.plate: city.name for city in PILOT_CITIES}


def model_vs_station(modelled: pd.DataFrame, measured: pd.DataFrame) -> pd.DataFrame:
    """Daily CAMS against the station mean: bias, MAE and correlation."""
    merged = modelled.merge(measured, on=["plate", "date"], suffixes=("_cams", "_station"))
    rows = []
    for plate, group in merged.groupby("plate"):
        for pollutant in POLLUTANTS:
            pair = group[[f"{pollutant}_cams", f"{pollutant}_station"]].dropna()
            if len(pair) < 30:
                continue
            cams, station = pair.iloc[:, 0], pair.iloc[:, 1]
            rows.append(
                {
                    "plate": plate,
                    "city": NAMES[int(str(plate))],
                    "pollutant": pollutant,
                    "days": len(pair),
                    "station_mean": station.mean(),
                    "cams_mean": cams.mean(),
                    "bias": (cams - station).mean(),
                    "mae": (cams - station).abs().mean(),
                    "pearson_r": cams.corr(station),
                }
            )
    return pd.DataFrame(rows)


def _table(frame: pd.DataFrame, fmt: str = "{:.2f}") -> list[str]:
    header = list(map(str, frame.columns))
    lines = ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header)]
    for row in frame.itertuples(index=False):
        cells = [fmt.format(v) if isinstance(v, float) else str(v) for v in row]
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def model_card(
    models: list[CityModel],
    overlap: pd.DataFrame,
    causes: pd.DataFrame,
    bias: pd.DataFrame,
) -> str:
    setup = pd.DataFrame(
        [
            {
                "city": NAMES[m.plate],
                "days": m.days_available,
                "pollutants": ", ".join(m.features),
                "min_samples": m.min_samples,
                "eps": m.eps,
                "anomalies": int(m.flags["dbscan"].sum()),
                "rate": f"{m.flags['dbscan'].mean():.1%}",
            }
            for m in models
        ]
    )
    flagged = pd.DataFrame(
        [{"city": NAMES[m.plate], **m.flags.sum().astype(int).to_dict()} for m in models]
    )
    mean_overlap = overlap.pivot_table(
        index="method_a", columns="method_b", values="jaccard", aggfunc="mean"
    )
    mean_overlap = mean_overlap.loc[list(METHODS), list(METHODS)].reset_index()
    cause_counts = causes["cause"].value_counts().rename_axis("cause").reset_index(name="days")
    bias_view = bias[bias["pollutant"].isin(["pm10", "pm2_5", "nitrogen_dioxide"])][
        ["city", "pollutant", "days", "station_mean", "cams_mean", "bias", "pearson_r"]
    ]
    return "\n".join(
        [
            "# Model card: unusual air quality days",
            "",
            f"Trained {date.today()} with `python -m ml.anomaly`.",
            "",
            "## Task",
            "",
            "Flag days whose combination of pollutant levels is unusual for that city. There "
            "are no labels, so the result is judged by agreement between methods and by "
            "whether weather and dust explain the flagged days.",
            "",
            "## Data",
            "",
            "Measured daily means from the National Air Quality Monitoring Network (D2): "
            "fixed stations within 30 km of each provincial capital, averaged per city after "
            "the cleaning in `pipeline/preprocess_stations.py`. Pollutants reported on fewer "
            "than 60% of days are left out for that city; days missing any remaining "
            "pollutant are skipped. Each city's vector is standardised on its own.",
            "",
            "## DBSCAN setup",
            "",
            "min_samples = 2 × dimensions. eps is the k-distance just before the knee of the "
            "sorted k-distance curve (kneed, k = min_samples), so the first day past the bend "
            "is already outside eps.",
            "",
            *_table(setup, "{:.3f}"),
            "",
            "## Days flagged by each method",
            "",
            "Isolation Forest and LOF use DBSCAN's anomaly rate as their contamination, so "
            "those three flag about the same number of days; IQR and z-score use their usual "
            "thresholds (1.5 × IQR, |z| > 3) on any pollutant.",
            "",
            *_table(flagged),
            "",
            "## Overlap between methods",
            "",
            "Jaccard index (shared days / days flagged by either), averaged over the cities.",
            "",
            *_table(mean_overlap.rename(columns={"method_a": "method"})),
            "",
            "## What explains the DBSCAN days",
            "",
            "Same-day context from the modelled tables: dust at or above the city's 90th "
            "percentile, wind and boundary layer at or below the 25th percentile (stagnant "
            "air), or a heating-season month. A day can have several causes.",
            "",
            *_table(cause_counts),
            "",
            "## Modelled (CAMS) against measured",
            "",
            "Daily values where both exist. Bias is CAMS minus station.",
            "",
            *_table(bias_view),
            "",
            "## Limitations",
            "",
            "- No ground truth: a flagged day is a day worth a look, not a confirmed event.",
            "- Stations change over time; the city mean on a day depends on which ones report.",
            "- Causes are rules on daily means, not attribution.",
            "",
        ]
    )


def model_section(rates: pd.DataFrame) -> str:
    """Model card section for the provinces scored on CAMS values."""
    if rates.empty:
        return ""
    share = rates[list(METHODS)].describe().loc[["min", "50%", "max"]] * 100
    share.index = ["min", "median", "max"]
    return "\n".join(
        [
            "",
            "## The other 75 provinces (CAMS)",
            "",
            f"{len(rates)} provinces have no station series in this project, so the same "
            "methods run on their daily CAMS values, with the same rules for eps, "
            "contamination and features. CAMS is a smooth model field: it misses local "
            "events that only a roadside station sees, and the flagged days are mostly "
            "regional episodes (dust, wildfire smoke, winter inversions). Share of days "
            "flagged by each method across these provinces, in percent:",
            "",
            *_table(share.round(1).reset_index().rename(columns={"index": "statistic"})),
            "",
        ]
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    measured = pd.read_parquet(PROCESSED / "stations_daily.parquet")
    modelled = pd.read_parquet(PROCESSED / "daily.parquet")

    stations = pd.read_csv(RAW / "stations" / "stations.csv")
    keep = pd.read_parquet(INTERIM / "stations_keep.parquet")
    latest_keep = keep[keep["year"] == keep["year"].max()].drop(columns="year")
    models, overlaps, rows, cause_rows = [], [], [], []
    model_rates: list[dict[str, object]] = []
    bundle: dict[int, dict[str, object]] = {}
    pilots = {city.plate for city in PILOT_CITIES}
    for city in PROVINCES:
        source = "station" if city.plate in pilots else "model"
        series = measured if source == "station" else modelled
        daily = series.loc[series["plate"] == city.plate, ["plate", "date", *POLLUTANTS]]
        if daily.empty:
            log.warning("anomaly: no %s data for %s", source, city.name)
            continue
        model = fit_city(city.plate, daily)
        if source == "station":
            models.append(model)
        else:
            model_rates.append(
                {"plate": city.plate, "days": model.days_available}
                | {m: float(model.flags[m].mean()) for m in METHODS}
            )

        overlap = (
            jaccard(model.flags)
            .rename_axis("method_a")
            .reset_index()
            .melt(id_vars="method_a", var_name="method_b", value_name="jaccard")
        )
        if source == "station":
            overlaps.append(overlap.assign(plate=city.plate))

        context = modelled[modelled["plate"] == city.plate].set_index("date")
        # Everything the worker needs to score new days without the history.
        bundle[city.plate] = {
            "source": source,
            "model": CityModel(
                model.plate,
                model.features,
                model.dates[-1:],
                model.eps,
                model.min_samples,
                model.k_distances[:0],
                model.flags.iloc[:0],
                model.scores.iloc[:0],
                model.dropped_pollutants,
                model.days_available,
                model.scale_mean,
                model.scale_std,
                model.core,
            ),
            # Station and pollutant pairs that qualified in the latest year.
            "keep": latest_keep[
                latest_keep["station_id"].isin(
                    stations.loc[stations["plate"] == city.plate, "station_id"]
                )
            ].set_index("station_id"),
            "thresholds": cause_thresholds(context),
        }
        dbscan_days = model.flags[model.flags["dbscan"]]
        causes = explain(dbscan_days, context)
        if source == "station":
            cause_rows.append(causes.to_frame().assign(plate=city.plate))

        for method in METHODS:
            days = model.flags.index[model.flags[method]]
            score = model.scores.get(method)
            for day in days:
                rows.append(
                    {
                        "plate": city.plate,
                        "date": day,
                        "method": method,
                        "score": float(score.loc[day]) if score is not None else np.nan,
                        "cause": causes.get(day, None) if method == "dbscan" else None,
                    }
                )
        log.info(
            "anomaly: %s, %d days, eps %.2f, %d DBSCAN anomalies",
            city.name,
            model.days_available,
            model.eps,
            int(model.flags["dbscan"].sum()),
        )

    anomalies = pd.DataFrame(rows)
    anomalies.to_parquet(PROCESSED / "anomalies.parquet", index=False)
    overlap_all = pd.concat(overlaps, ignore_index=True)
    overlap_all.to_csv(
        REPORTS / "anomaly_overlap.csv", index=False, float_format="%.4f", lineterminator="\n"
    )
    bias = model_vs_station(modelled, measured)
    bias.to_csv(
        REPORTS / "model_vs_station.csv", index=False, float_format="%.3f", lineterminator="\n"
    )
    target = MODELS / "anomaly"
    target.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, target / f"{date.today()}.joblib", compress=3)
    card = model_card(models, overlap_all, pd.concat(cause_rows), bias)
    card += model_section(pd.DataFrame(model_rates))
    (REPORTS / "model_card_anomaly.md").write_text(card, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    main()
