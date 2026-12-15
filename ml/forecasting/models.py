"""Forecasting models and their evaluation.

Baselines: persistence (tomorrow = today) and seasonal naive (the same
weekday a week earlier). Models: Linear Regression, Ridge and a Random
Forest. Hyperparameters are chosen with RandomizedSearchCV over a 5-fold
TimeSeriesSplit on training rows ordered by target date, so every validation
fold lies after the data it was fitted on.

One pooled model covers all 81 provinces (a dummy per province lets it learn
each one's level). Each tree of the forest is grown on a bootstrap sample of
at most ``MAX_TREE_ROWS`` rows: the forest as a whole still sees every row,
but a tree stays the size it had when only the six pilots were modelled, so
the saved model and the worker's memory stay small.
"""

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import RegressorMixin
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV, RandomizedSearchCV, TimeSeriesSplit
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler

RANDOM_STATE = 42
MAX_TREE_ROWS = 10_000
CV_SPLITS = 5
SEARCH_ITERATIONS = 12
# Leaves of at least four rows and at most 200 trees keep the 14 saved forests
# (two targets, seven horizons) to a few hundred megabytes in memory.
RF_SPACE: dict[str, list[Any]] = {
    "n_estimators": [100, 200],
    "max_depth": [None, 8, 12, 16, 24],
    "min_samples_leaf": [4, 8, 16],
    "max_features": [0.3, 0.5, 0.7, 1.0, "sqrt"],
}
# Parallel workers; each holds a copy of the forest it is growing.
N_JOBS = 4
RIDGE_ALPHAS = [0.01, 0.1, 1.0, 10.0, 100.0, 1000.0]

# European AQI bands and the EEA bands for daily PM2.5, in µg/m³.
BANDS = {
    "european_aqi": [20, 40, 60, 80, 100],
    "pm2_5": [10, 20, 25, 50, 75],
}


def time_order(meta: pd.DataFrame) -> np.ndarray:
    order: np.ndarray = np.argsort(meta["target_date"].to_numpy(), kind="stable")
    return order


def linear() -> Pipeline:
    return make_pipeline(StandardScaler(), LinearRegression())


def tune_ridge(x: pd.DataFrame, y: pd.Series) -> GridSearchCV:
    search = GridSearchCV(
        make_pipeline(StandardScaler(), Ridge()),
        {"ridge__alpha": RIDGE_ALPHAS},
        cv=TimeSeriesSplit(n_splits=CV_SPLITS),
        scoring="neg_mean_absolute_error",
    )
    return search.fit(x, y)


def _tree_rows(n_rows: int) -> int | None:
    return MAX_TREE_ROWS if n_rows > MAX_TREE_ROWS else None


def tune_forest(x: pd.DataFrame, y: pd.Series) -> RandomizedSearchCV:
    search = RandomizedSearchCV(
        RandomForestRegressor(
            random_state=RANDOM_STATE,
            n_jobs=N_JOBS,
            # The smallest fold fits on a sixth of the rows; the cap must fit it.
            max_samples=_tree_rows(len(y) // (CV_SPLITS + 1)),
        ),
        RF_SPACE,
        n_iter=SEARCH_ITERATIONS,
        cv=TimeSeriesSplit(n_splits=CV_SPLITS),
        scoring="neg_mean_absolute_error",
        random_state=RANDOM_STATE,
    )
    return search.fit(x, y)


def forest(params: dict[str, Any], n_rows: int = 0) -> RandomForestRegressor:
    return RandomForestRegressor(
        random_state=RANDOM_STATE, n_jobs=N_JOBS, max_samples=_tree_rows(n_rows), **params
    )


def category(values: np.ndarray, target: str) -> np.ndarray:
    result: np.ndarray = np.digitize(values, BANDS[target])
    return result


def scores(y: np.ndarray, prediction: np.ndarray, target: str) -> dict[str, float]:
    return {
        "mae": float(mean_absolute_error(y, prediction)),
        "rmse": float(np.sqrt(mean_squared_error(y, prediction))),
        "r2": float(r2_score(y, prediction)),
        "category_accuracy": float((category(y, target) == category(prediction, target)).mean()),
    }


def residual_interval(
    model: RegressorMixin, x: pd.DataFrame, y: pd.Series, order: np.ndarray
) -> tuple[float, float]:
    """10th and 90th percentile of errors on the last time-series fold, fitted
    on everything before it: the band shown around each forecast."""
    train_index, valid_index = list(TimeSeriesSplit(n_splits=CV_SPLITS).split(order))[-1]
    fit_rows, valid_rows = order[train_index], order[valid_index]
    fitted = model.fit(x.iloc[fit_rows], y.iloc[fit_rows])
    errors = y.iloc[valid_rows].to_numpy() - fitted.predict(x.iloc[valid_rows])
    low, high = np.quantile(errors, [0.1, 0.9])
    return float(low), float(high)


@dataclass
class HorizonResult:
    target: str
    horizon: int
    metrics: pd.DataFrame
    predictions: pd.DataFrame
    models: dict[str, Any] = field(default_factory=dict)
    interval: tuple[float, float] = (0.0, 0.0)
    params: dict[str, Any] = field(default_factory=dict)
