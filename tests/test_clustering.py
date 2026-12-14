import numpy as np
import pandas as pd

from ml.clustering.features import CANDIDATES, drop_correlated, prepare, to_original_units
from ml.clustering.model import choose_k, fit, most_similar, name_cluster, scan


def _table(n: int = 40, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    data = {column: rng.lognormal(1.0, 0.6, n) for column in CANDIDATES}
    # Two well-separated groups so K-Means has something to find.
    data["density"][: n // 2] *= 20
    data["nitrogen_dioxide_mean"][: n // 2] *= 5
    data["good_aqi_day_share"] = rng.uniform(0.2, 1.0, n)
    data["pm10_mean"] = data["pm2_5_mean"] * 1.5 + rng.normal(0, 0.01, n)
    return pd.DataFrame({"plate": range(1, n + 1), **data})


def test_drop_correlated_keeps_one_of_each_pair() -> None:
    frame = pd.DataFrame({"a": [1.0, 2, 3, 4], "b": [2.0, 4, 6, 8.1], "c": [4.0, 1, 3, 2]})
    kept, dropped = drop_correlated(frame, 0.9)
    assert len(kept) == 2 and "c" in kept
    assert len(dropped) == 1


def test_prepare_drops_the_redundant_pollutant_and_standardises() -> None:
    prepared = prepare(_table())
    assert ("pm10_mean" in prepared.features) != ("pm2_5_mean" in prepared.features)
    assert np.allclose(prepared.scaled.mean(), 0, atol=1e-9)
    assert np.allclose(prepared.scaled.std(ddof=0), 1)


def test_original_units_round_trip() -> None:
    prepared = prepare(_table())
    back = to_original_units(prepared, prepared.scaled.to_numpy())
    expected = prepared.raw[prepared.features].reset_index(drop=True)
    assert np.allclose(back.to_numpy(), expected.to_numpy())


def test_scan_is_reproducible_and_choice_is_in_range() -> None:
    x = prepare(_table()).scaled.to_numpy()
    first, second = scan(x), scan(x)
    pd.testing.assert_frame_equal(first, second)
    assert 2 <= choose_k(first).k <= 8


def test_fit_and_similarity() -> None:
    prepared = prepare(_table())
    result = fit(prepared, 2)
    assert result.labels.nunique() == 2
    similar = most_similar(result.distances, n=3)
    assert (similar["plate"] != similar["similar_plate"]).all()
    assert similar.groupby("plate").size().eq(3).all()


def test_cluster_names_follow_the_largest_deviation() -> None:
    centroid = pd.Series({"density": 2.0, "museum_per_100k": -1.5, "ozone_mean": 0.1})
    assert name_cluster(centroid, 0) == "high population density, low museums per person"
    assert name_cluster(centroid, 1) == "nüfus yoğunluğu yüksek, kişi başı müze düşük"
