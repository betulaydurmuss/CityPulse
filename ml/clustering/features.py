"""Turn the province table into the matrix K-Means reads.

Steps, each recorded so the model card can list them:

1. keep the candidate indicators (profile, not size: density, not population);
2. log(1+x) for right-skewed indicators (skewness above 1);
3. drop indicators where one value covers more than 95% of provinces;
4. for every pair correlated above 0.90, drop the one more correlated with
   the rest, so no dimension is counted twice;
5. standardise to mean 0 and standard deviation 1.
"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

CANDIDATES = (
    "density",
    "pm2_5_mean",
    "pm10_mean",
    "nitrogen_dioxide_mean",
    "ozone_mean",
    "sulphur_dioxide_mean",
    "carbon_monoxide_mean",
    "good_aqi_day_share",
    "hospital_per_100k",
    "school_per_100k",
    "university_per_100k",
    "library_per_100k",
    "museum_per_100k",
    "theatre_per_100k",
    "cinema_per_100k",
    "restaurant_per_100k",
    "cafe_per_100k",
    "park_per_100k",
    "historic_per_100k",
    "transit_stops_per_km2",
    "green_m2_per_person",
)
SKEW_LIMIT = 1.0
DOMINANT_VALUE_SHARE = 0.95
CORRELATION_LIMIT = 0.90

LABELS: dict[str, tuple[str, str]] = {
    "density": ("population density", "nüfus yoğunluğu"),
    "pm2_5_mean": ("PM2.5", "PM2.5"),
    "pm10_mean": ("PM10", "PM10"),
    "nitrogen_dioxide_mean": ("NO₂", "NO₂"),
    "ozone_mean": ("ozone", "ozon"),
    "sulphur_dioxide_mean": ("SO₂", "SO₂"),
    "carbon_monoxide_mean": ("CO", "CO"),
    "good_aqi_day_share": ("share of clean-air days", "temiz hava günü oranı"),
    "hospital_per_100k": ("hospitals per person", "kişi başı hastane"),
    "school_per_100k": ("schools per person", "kişi başı okul"),
    "university_per_100k": ("universities per person", "kişi başı üniversite"),
    "library_per_100k": ("libraries per person", "kişi başı kütüphane"),
    "museum_per_100k": ("museums per person", "kişi başı müze"),
    "theatre_per_100k": ("theatres per person", "kişi başı tiyatro"),
    "cinema_per_100k": ("cinemas per person", "kişi başı sinema"),
    "restaurant_per_100k": ("restaurants per person", "kişi başı restoran"),
    "cafe_per_100k": ("cafés per person", "kişi başı kafe"),
    "park_per_100k": ("parks per person", "kişi başı park"),
    "historic_per_100k": ("historic sites per person", "kişi başı tarihî yer"),
    "transit_stops_per_km2": ("transit stop density", "durak yoğunluğu"),
    "green_m2_per_person": ("green space per person", "kişi başı yeşil alan"),
}


@dataclass
class Prepared:
    raw: pd.DataFrame
    transformed: pd.DataFrame
    scaled: pd.DataFrame
    scaler: StandardScaler
    logged: list[str] = field(default_factory=list)
    dropped_dominant: list[str] = field(default_factory=list)
    dropped_correlated: list[tuple[str, str, float]] = field(default_factory=list)

    @property
    def features(self) -> list[str]:
        return list(self.scaled.columns)


def drop_correlated(
    frame: pd.DataFrame, limit: float
) -> tuple[list[str], list[tuple[str, str, float]]]:
    """Greedy: while a pair exceeds ``limit``, drop the member with the higher
    mean absolute correlation to everything else. Returns kept columns and
    (dropped, kept partner, r) triples."""
    kept = [str(column) for column in frame.columns]
    dropped: list[tuple[str, str, float]] = []
    while True:
        signed = frame[kept].corr().to_numpy()
        corr = np.abs(signed)
        upper = np.where(np.triu(np.ones(corr.shape, dtype=bool), k=1), corr, 0.0)
        if upper.max() <= limit:
            return kept, dropped
        i, j = np.unravel_index(int(upper.argmax()), upper.shape)
        mean_corr = corr.mean(axis=0)
        loser, winner = (i, j) if mean_corr[i] >= mean_corr[j] else (j, i)
        dropped.append((kept[loser], kept[winner], float(signed[loser, winner])))
        kept.pop(loser)


def prepare(table: pd.DataFrame) -> Prepared:
    raw = table.set_index("plate")[list(CANDIDATES)].astype(float)
    transformed = raw.copy()
    skewness = transformed.skew()
    logged = [column for column in CANDIDATES if float(skewness[column]) > SKEW_LIMIT]
    transformed[logged] = np.log1p(transformed[logged])

    dominant = [
        column
        for column in CANDIDATES
        if float(transformed[column].value_counts(normalize=True).iloc[0]) > DOMINANT_VALUE_SHARE
    ]
    transformed = transformed.drop(columns=dominant)

    kept, dropped = drop_correlated(transformed, CORRELATION_LIMIT)
    transformed = transformed[kept]

    scaler = StandardScaler()
    scaled = pd.DataFrame(
        scaler.fit_transform(transformed), index=transformed.index, columns=transformed.columns
    )
    return Prepared(raw, transformed, scaled, scaler, logged, dominant, dropped)


def to_original_units(prepared: Prepared, scaled_rows: np.ndarray) -> pd.DataFrame:
    """Undo scaling and log(1+x), so a centroid reads in µg/m³, per 100k, ..."""
    values = pd.DataFrame(prepared.scaler.inverse_transform(scaled_rows), columns=prepared.features)
    logged = [column for column in prepared.logged if column in values]
    values[logged] = np.expm1(values[logged])
    return values
