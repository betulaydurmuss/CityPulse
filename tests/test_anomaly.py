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


def test_new_days_are_scored_against_the_core_points() -> None:
    from ml.anomaly.model import score_days

    rng = np.random.default_rng(42)
    dates = pd.date_range("2024-01-01", periods=400)
    daily = pd.DataFrame(
        {p: rng.normal(20, 2, len(dates)) for p in POLLUTANTS}, index=dates
    ).reset_index(names="date")
    model = fit_city(6, daily)
    new = pd.DataFrame(
        {p: [20.0, 200.0] for p in POLLUTANTS},
        index=pd.to_datetime(["2026-12-01", "2026-12-02"]),
    )
    scored = score_days(model, new)
    assert scored["unusual"].tolist() == [False, True]
    assert scored["score"].iloc[1] > model.eps


def test_describe_names_every_matching_cause() -> None:
    from ml.anomaly.model import describe

    thresholds = {"dust_high": 50.0, "wind_low": 5.0, "blh_low": 300.0}
    calm = pd.Series({"dust": 60.0, "wind_speed_mean": 3.0, "blh_mean": 200.0})
    assert describe(calm, 1, thresholds) == "dust transport, stagnant air, heating season"
    windy = pd.Series({"dust": 0.0, "wind_speed_mean": 20.0, "blh_mean": 900.0})
    assert describe(windy, 7, thresholds) == "unexplained"
