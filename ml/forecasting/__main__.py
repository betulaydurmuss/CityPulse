"""Train and evaluate the 1-7 day forecasts: ``python -m ml.forecasting``.

For each target (daily PM2.5 and European AQI) and horizon (1-7 days) the
script fits Linear Regression, Ridge and a Random Forest on the training
period and scores them, with the two baselines, on the untouched test period
(the last six months). The Random Forest is tuned once per target, at the
one-day horizon, and the chosen settings are reused for longer horizons;
Ridge's alpha is tuned for every horizon.

Writes ``reports/forecast_metrics.csv``, ``reports/model_card_forecasting.md``,
``data/processed/forecast_test.parquet`` and
``models/forecasting/<date>.joblib``.
"""

import argparse
import logging
from datetime import date
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance

from ml.forecasting.dataset import (
    HORIZONS,
    TARGETS,
    TEST_START,
    TrainOnlyImputer,
    make_rows,
    winsor_limits,
)
from ml.forecasting.models import (
    CV_SPLITS,
    N_JOBS,
    RANDOM_STATE,
    SEARCH_ITERATIONS,
    forest,
    linear,
    residual_interval,
    scores,
    time_order,
    tune_forest,
    tune_ridge,
)
from pipeline.config import MODELS, PILOT_CITIES, PROCESSED, REPORTS

log = logging.getLogger(__name__)
NAMES = {city.plate: city.name for city in PILOT_CITIES}
LABELS = {"pm2_5": "PM2.5 (µg/m³)", "european_aqi": "European AQI"}
METHODS = ("persistence", "seasonal_naive", "linear", "ridge", "random_forest")


def run(
    features: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any], dict[str, Any]]:
    metric_rows: list[dict[str, Any]] = []
    predictions: list[pd.DataFrame] = []
    bundle: dict[str, Any] = {}
    extra: dict[str, Any] = {"params": {}, "importance": {}, "per_city": {}, "rows": {}}
    for target in TARGETS:
        rf_params: dict[str, Any] = {}
        for horizon in HORIZONS:
            train, test = make_rows(features, target, horizon).split()
            order = time_order(train.meta)
            x_train = train.x.iloc[order]
            meta_train = train.meta.iloc[order]
            imputer = TrainOnlyImputer().fit(x_train, meta_train)
            x_train = imputer.transform(x_train, meta_train)
            x_test = imputer.transform(test.x, test.meta)
            low, high = winsor_limits(train.y)
            y_train = train.y.iloc[order].clip(low, high)

            if horizon == 1:
                search = tune_forest(x_train, y_train)
                rf_params = dict(search.best_params_)
                extra["params"][target] = rf_params
                log.info("forecasting: %s forest settings %s", target, rf_params)
            ridge = tune_ridge(x_train, y_train)
            models = {
                "linear": linear().fit(x_train, y_train),
                "ridge": ridge.best_estimator_,
                "random_forest": forest(rf_params, len(y_train)).fit(x_train, y_train),
            }
            interval = residual_interval(
                forest(rf_params, len(y_train)), x_train, y_train, np.arange(len(y_train))
            )

            actual = test.y.to_numpy()
            outputs = {
                "persistence": test.meta["persistence"].to_numpy(),
                "seasonal_naive": test.meta["seasonal_naive"].to_numpy(),
                **{name: model.predict(x_test) for name, model in models.items()},
            }
            for method, prediction in outputs.items():
                metric_rows.append(
                    {"target": target, "horizon": horizon, "method": method}
                    | scores(actual, prediction, target)
                )
            frame = test.meta[["plate", "origin_date", "target_date"]].copy()
            frame["target"], frame["horizon"], frame["actual"] = target, horizon, actual
            for method, prediction in outputs.items():
                frame[method] = prediction
            frame["rf_low"] = frame["random_forest"] + interval[0]
            frame["rf_high"] = frame["random_forest"] + interval[1]
            predictions.append(frame)

            if horizon == 1:
                result = permutation_importance(
                    models["random_forest"],
                    x_test,
                    actual,
                    n_repeats=5,
                    random_state=RANDOM_STATE,
                    scoring="neg_mean_absolute_error",
                    n_jobs=N_JOBS,
                )
                extra["importance"][target] = pd.Series(
                    result.importances_mean, index=x_test.columns
                ).sort_values(ascending=False)
                extra["per_city"][target] = frame.groupby("plate").apply(
                    lambda g: pd.Series(
                        {
                            m: float(np.abs(g[m] - g["actual"]).mean())
                            for m in ("persistence", "ridge", "random_forest")
                        }
                    ),
                    include_groups=False,
                )
                extra["rows"][target] = (len(train.y), len(test.y))

            bundle[f"{target}_h{horizon}"] = {
                "random_forest": models["random_forest"],
                "ridge": models["ridge"],
                "imputer": imputer,
                "columns": list(x_train.columns),
                "interval": interval,
                "winsor": (low, high),
            }
            log.info(
                "forecasting: %s h=%d, forest MAE %.2f, persistence MAE %.2f",
                target,
                horizon,
                metric_rows[-1]["mae"],
                metric_rows[-5]["mae"],
            )
    return pd.DataFrame(metric_rows), pd.concat(predictions), bundle, extra


def _table(frame: pd.DataFrame, fmt: str = "{:.2f}") -> list[str]:
    header = list(map(str, frame.columns))
    lines = ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header)]
    for row in frame.itertuples(index=False):
        cells = [fmt.format(v) if isinstance(v, float) else str(v) for v in row]
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def model_card(metrics: pd.DataFrame, extra: dict[str, Any]) -> str:
    sections: list[str] = []
    verdicts: list[str] = []
    for target in TARGETS:
        view = metrics[metrics["target"] == target]
        mae = view.pivot_table(index="horizon", columns="method", values="mae")[list(METHODS)]
        h1 = view[view["horizon"] == 1].set_index("method").loc[list(METHODS)]
        h1 = h1[["mae", "rmse", "r2", "category_accuracy"]].reset_index()
        rf = float(mae["random_forest"].to_numpy()[0])
        base = float(mae["persistence"].to_numpy()[0])
        gain = 1 - rf / base
        verdict = (
            f"**{LABELS[target]}: the Random Forest {'beats' if rf < base else 'does not beat'} "
            f"persistence at one day** (MAE {rf:.2f} against {base:.2f}, "
            f"{gain:.0%} lower error)."
        )
        verdicts.append(verdict)
        importance = extra["importance"][target].head(8)
        everywhere = extra["per_city"][target]
        per_city = everywhere[everywhere.index.isin(list(NAMES))].copy()
        per_city.index = [NAMES[int(p)] for p in per_city.index]
        beaten = int((everywhere["random_forest"] < everywhere["persistence"]).sum())
        train_rows, test_rows = extra["rows"][target]
        sections += [
            f"## {LABELS[target]}",
            "",
            f"{train_rows:,} training rows and {test_rows:,} test rows at one day. Forest "
            f"settings: `{extra['params'][target]}`.",
            "",
            "One day ahead, test period:",
            "",
            *_table(h1.rename(columns={"category_accuracy": "band accuracy"})),
            "",
            "MAE by horizon (days):",
            "",
            *_table(mae.reset_index().astype({"horizon": int})),
            "",
            "MAE one day ahead, per pilot city:",
            "",
            *_table(per_city.rename_axis("city").reset_index()),
            "",
            f"Across all {len(everywhere)} provinces the forest beats persistence one day "
            f"ahead in {beaten}; its median MAE is "
            f"{everywhere['random_forest'].median():.2f} against "
            f"{everywhere['persistence'].median():.2f} for persistence.",
            "",
            "Permutation importance one day ahead (increase in MAE when the column is "
            "shuffled): " + ", ".join(f"{name} {value:.2f}" for name, value in importance.items()),
            "",
        ]
    return "\n".join(
        [
            "# Model card: air quality forecast",
            "",
            f"Trained {date.today()} with `python -m ml.forecasting`.",
            "",
            "## Task",
            "",
            "Forecast the daily mean PM2.5 and European AQI of each of the 81 provincial "
            "capitals one to seven days ahead. One model per target and horizon (direct "
            "multi-step), pooled over the provinces with a dummy per province.",
            "",
            *[f"- {v}" for v in verdicts],
            "",
            "## Data and split",
            "",
            "Daily CAMS air quality and ERA5 weather from `data/processed/features_daily.parquet`. "
            "Features known at the end of the origin day (the target today, lags of 1, 2, 3 and "
            "7 days for six pollutants, 3- and 7-day means), the weather and calendar of the "
            "target day, and the city one-hot. Training uses reanalysis weather for the target "
            "day; in production it comes from the Open-Meteo forecast, which is less accurate, "
            "so live errors will be somewhat larger than the test errors below.",
            "",
            f"Test period: target dates from {TEST_START.date()} on, never used for fitting or "
            "tuning. Inside training, every statistic is learned from training rows only: "
            "the boundary layer gap (2024-01 to 2024-06) is filled with the training median for "
            "the same city and month and flagged, other gaps with training medians, and the "
            "target is clipped to its training 1st and 99th percentiles before fitting.",
            "",
            "## Models",
            "",
            "- Baselines: persistence (target day = origin day) and seasonal naive (same "
            "weekday one week before the target day).",
            "- Linear Regression and Ridge (alpha tuned per horizon), both on standardised "
            "features.",
            f"- Random Forest, random_state = {RANDOM_STATE}, tuned with RandomizedSearchCV "
            f"({SEARCH_ITERATIONS} settings) over a {CV_SPLITS}-fold TimeSeriesSplit at one "
            "day and reused for longer horizons.",
            "- Uncertainty band: the 10th to 90th percentile of the forest's errors on the "
            "last time-series fold of the training period.",
            "",
            "Band accuracy counts days whose forecast falls in the same band as the actual "
            "value (European AQI bands 20/40/60/80/100; EEA PM2.5 bands 10/20/25/50/75 µg/m³).",
            "",
            *sections,
            "## Limitations",
            "",
            "- The target is CAMS, a model. It tracks the stations' day-to-day changes but "
            "misses part of their level (see the anomaly model card); these forecasts describe "
            "the CAMS series.",
            "- Error grows little with the horizon because training and testing both use the "
            "observed weather of the target day. With forecast weather, which loses skill after "
            "a few days, live errors at five to seven days will be noticeably larger.",
            "- Six months of test data cover one summer and one autumn, not a full winter.",
            "",
        ]
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    features = pd.read_parquet(PROCESSED / "features_daily.parquet")
    metrics, predictions, bundle, extra = run(features)
    metrics.to_csv(
        REPORTS / "forecast_metrics.csv", index=False, float_format="%.4f", lineterminator="\n"
    )
    predictions.to_parquet(PROCESSED / "forecast_test.parquet", index=False)
    target = MODELS / "forecasting"
    target.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, target / f"{date.today()}.joblib", compress=3)
    card = model_card(metrics, extra)
    (REPORTS / "model_card_forecasting.md").write_text(card, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    main()
