"""Unusual air quality days per city: DBSCAN against four simpler detectors.

Input is one row per city and day of measured station data (D2). Each city
gets its own model, because "unusual" only means something against that
city's normal. Pollutants that a city's stations rarely report are left out,
and days missing any remaining pollutant are skipped, since DBSCAN needs a
complete vector.

DBSCAN: min_samples = 2 × dimensions; eps is the k-distance just before the
knee of the sorted k-distance curve (k = min_samples), found with kneed.
Points labelled -1 are anomalies.

The comparison detectors:

- IQR: any pollutant outside [Q1 - 1.5 IQR, Q3 + 1.5 IQR];
- z-score: any pollutant with |z| > 3;
- Isolation Forest and LOF with contamination set to DBSCAN's anomaly rate,
  so all three model-based detectors flag the same number of days and their
  overlap can be compared directly.
"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from kneed import KneeLocator
from sklearn.cluster import DBSCAN
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor, NearestNeighbors
from sklearn.preprocessing import StandardScaler

RANDOM_STATE = 42
POLLUTANTS = (
    "pm10",
    "pm2_5",
    "nitrogen_dioxide",
    "ozone",
    "sulphur_dioxide",
    "carbon_monoxide",
)
MIN_DAY_SHARE = 0.6
METHODS = ("dbscan", "iqr", "zscore", "isolation_forest", "lof")


@dataclass
class CityModel:
    plate: int
    features: list[str]
    dates: pd.DatetimeIndex
    eps: float
    min_samples: int
    k_distances: np.ndarray
    flags: pd.DataFrame
    scores: pd.DataFrame
    dropped_pollutants: list[str] = field(default_factory=list)
    days_available: int = 0
    # What the worker needs to score new days: the scaling and DBSCAN's core
    # points. A new day is unusual when no core point lies within eps.
    scale_mean: np.ndarray = field(default_factory=lambda: np.empty(0))
    scale_std: np.ndarray = field(default_factory=lambda: np.empty(0))
    core: np.ndarray = field(default_factory=lambda: np.empty((0, 0)))


def usable_matrix(daily: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Keep pollutants present on at least 60% of days, then complete days."""
    share = daily[list(POLLUTANTS)].notna().mean()
    features = [p for p in POLLUTANTS if share[p] >= MIN_DAY_SHARE]
    matrix = daily.set_index("date")[features].dropna()
    return matrix, features


def k_distance_eps(x: np.ndarray, k: int) -> tuple[float, np.ndarray]:
    # The query point is its own nearest neighbour, so ask for k + 1.
    distances, _ = NearestNeighbors(n_neighbors=k + 1).fit(x).kneighbors(x)
    kth = np.sort(distances[:, -1])
    knee = KneeLocator(np.arange(len(kth)), kth, curve="convex", direction="increasing").knee
    # kneed returns the first point past the bend; on a curve with a sharp
    # jump that point is already an outlier, so eps is the distance just
    # before it: the last one before the curve turns upward.
    eps = float(kth[max(int(knee) - 1, 0)]) if knee is not None else float(np.quantile(kth, 0.95))
    return eps, kth


def iqr_days(frame: pd.DataFrame) -> pd.Series:
    q1, q3 = frame.quantile(0.25), frame.quantile(0.75)
    spread = q3 - q1
    outside = (frame < q1 - 1.5 * spread) | (frame > q3 + 1.5 * spread)
    flags: pd.Series = outside.any(axis=1)
    return flags


def z_days(scaled: pd.DataFrame) -> pd.Series:
    flags: pd.Series = (scaled.abs() > 3).any(axis=1)
    return flags


def fit_city(plate: int, daily: pd.DataFrame) -> CityModel:
    matrix, features = usable_matrix(daily)
    dropped = [p for p in POLLUTANTS if p not in features]
    scaler = StandardScaler().fit(matrix)
    x = scaler.transform(matrix)
    scaled = pd.DataFrame(x, index=matrix.index, columns=features)
    min_samples = 2 * len(features)

    eps, kth = k_distance_eps(x, min_samples)
    dbscan_model = DBSCAN(eps=eps, min_samples=min_samples).fit(x)
    labels = dbscan_model.labels_
    dbscan = pd.Series(labels == -1, index=matrix.index)
    rate = float(dbscan.mean())
    contamination = min(max(rate, 0.001), 0.5)

    forest = IsolationForest(
        n_estimators=300, contamination=contamination, random_state=RANDOM_STATE
    ).fit(x)
    lof = LocalOutlierFactor(n_neighbors=min_samples, contamination=contamination)
    lof_labels = lof.fit_predict(x)

    flags = pd.DataFrame(
        {
            "dbscan": dbscan,
            "iqr": iqr_days(matrix),
            "zscore": z_days(scaled),
            "isolation_forest": pd.Series(forest.predict(x) == -1, index=matrix.index),
            "lof": pd.Series(lof_labels == -1, index=matrix.index),
        }
    )
    # Higher score = more unusual, on each method's own scale.
    scores = pd.DataFrame(
        {
            "dbscan": NearestNeighbors(n_neighbors=min_samples + 1).fit(x).kneighbors(x)[0][:, -1],
            "zscore": scaled.abs().max(axis=1).to_numpy(),
            "isolation_forest": -forest.score_samples(x),
            "lof": -lof.negative_outlier_factor_,
        },
        index=matrix.index,
    )
    return CityModel(
        plate,
        features,
        pd.DatetimeIndex(matrix.index),
        eps,
        min_samples,
        kth,
        flags,
        scores,
        dropped,
        len(matrix),
        np.asarray(scaler.mean_),
        np.asarray(scaler.scale_),
        np.asarray(dbscan_model.components_),
    )


def score_days(model: CityModel, days: pd.DataFrame) -> pd.DataFrame:
    """Score new days against a fitted city: distance to the nearest core point
    in the training scale, and whether it exceeds eps. Days missing one of the
    model's pollutants are skipped."""
    matrix = days[model.features].dropna()
    if matrix.empty:
        return pd.DataFrame(columns=["score", "unusual"])
    x = (matrix.to_numpy() - model.scale_mean) / model.scale_std
    distances, _ = NearestNeighbors(n_neighbors=1).fit(model.core).kneighbors(x)
    score = distances[:, 0]
    return pd.DataFrame({"score": score, "unusual": score > model.eps}, index=matrix.index)


def jaccard(flags: pd.DataFrame) -> pd.DataFrame:
    methods = list(flags.columns)
    values = np.zeros((len(methods), len(methods)))
    for i, a in enumerate(methods):
        for j, b in enumerate(methods):
            union = (flags[a] | flags[b]).sum()
            values[i, j] = (flags[a] & flags[b]).sum() / union if union else np.nan
    return pd.DataFrame(values, index=methods, columns=methods)


HEATING_MONTHS = (11, 12, 1, 2, 3)


def cause_thresholds(context: pd.DataFrame) -> dict[str, float]:
    """A city's own percentiles over the whole period: high dust, low wind and
    a shallow boundary layer."""
    return {
        "dust_high": float(context["dust"].quantile(0.9)),
        "wind_low": float(context["wind_speed_mean"].quantile(0.25)),
        "blh_low": float(context["blh_mean"].quantile(0.25)),
    }


def describe(row: pd.Series, month: int, thresholds: dict[str, float]) -> str:
    reasons = []
    if row["dust"] >= thresholds["dust_high"]:
        reasons.append("dust transport")
    if row["wind_speed_mean"] <= thresholds["wind_low"] and (
        pd.isna(row["blh_mean"]) or row["blh_mean"] <= thresholds["blh_low"]
    ):
        reasons.append("stagnant air")
    if month in HEATING_MONTHS:
        reasons.append("heating season")
    return ", ".join(reasons) if reasons else "unexplained"


def explain(days: pd.DataFrame, context: pd.DataFrame) -> pd.Series:
    """Likely cause for each anomaly day from same-day weather and dust.

    ``context`` is the city's daily modelled table (weather and CAMS dust).
    """
    thresholds = cause_thresholds(context)
    causes = [
        describe(context.loc[day], day.month, thresholds) if day in context.index else "unknown"
        for day in days.index
    ]
    return pd.Series(causes, index=days.index, name="cause")
