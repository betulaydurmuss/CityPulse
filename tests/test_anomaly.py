import numpy as np
import pandas as pd

from ml.anomaly.model import POLLUTANTS, explain, fit_city, jaccard, usable_matrix
from pipeline.fetch_stations import readings_frame


def _daily(n: int = 400, outliers: int = 6, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    data = {p: rng.normal(30, 3, n) for p in POLLUTANTS}
    frame = pd.DataFrame({"plate": 6, "date": pd.date_range("2024-01-01", periods=n), **data})
    # Smog days of different strength, the way real ones arrive.
    for column in ("pm10", "pm2_5"):
        frame.loc[: outliers - 1, column] = np.linspace(60, 150, outliers)
    return frame


def test_dbscan_finds_the_planted_days_and_agrees_with_isolation_forest() -> None:
    model = fit_city(6, _daily())
    flagged = set(model.flags.index[model.flags["dbscan"]])
    planted = set(pd.date_range("2024-01-01", periods=6))
    assert planted <= flagged
    assert model.flags["dbscan"].mean() < 0.1
    overlap = jaccard(model.flags)
    assert overlap.loc["dbscan", "isolation_forest"] > 0.5


def test_runs_are_reproducible() -> None:
    first, second = fit_city(6, _daily()), fit_city(6, _daily())
    pd.testing.assert_frame_equal(first.flags, second.flags)


def test_rarely_measured_pollutants_are_left_out() -> None:
    daily = _daily()
    daily.loc[daily.index[:300], "ozone"] = np.nan
    matrix, features = usable_matrix(daily)
    assert "ozone" not in features
    assert len(matrix) == len(daily)


def test_jaccard_of_identical_flags_is_one() -> None:
    flags = pd.DataFrame({"a": [True, False, True], "b": [True, False, True]})
    assert jaccard(flags).loc["a", "b"] == 1.0


def test_explain_names_dust_and_stagnant_air() -> None:
    days = pd.date_range("2024-07-01", periods=40)
    context = pd.DataFrame(
        {
            "dust": np.linspace(1, 5, 40),
            "wind_speed_mean": np.linspace(5, 20, 40)[::-1],
            "blh_mean": np.linspace(300, 1500, 40)[::-1],
        },
        index=days,
    )
    context.iloc[0, 0] = 90.0
    context.iloc[1, 1:] = [1.0, 50.0]
    causes = explain(context.iloc[:3], context)
    assert causes.tolist() == ["dust transport", "stagnant air", "unexplained"]


def test_station_readings_move_from_local_time_to_utc() -> None:
    records = [{"ReadTime": "2023-01-01T03:00:00", "Stationid": "x", "PM10": 12.5}]
    frame = readings_frame(records, "x")
    assert frame.loc[0, "time"] == pd.Timestamp("2023-01-01T00:00:00Z")
    assert frame.loc[0, "pm10"] == np.float32(12.5)
    assert np.isnan(frame.loc[0, "ozone"])
