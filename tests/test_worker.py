from datetime import date

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from ml.forecasting.dataset import HORIZONS, TARGETS, TrainOnlyImputer, make_rows
from worker.jobs import drop_outages, forecast_rows, latest_origin


def _daily(days: int) -> pd.DataFrame:
    """Two cities; air quality stops at 2026-12-13, weather runs a week past it."""
    dates = pd.date_range("2026-10-01", periods=days)
    frames = []
    for plate in (6, 34):
        values = 10 + np.arange(days, dtype=float) % 9 + plate / 10
        frame = pd.DataFrame(
            {
                "plate": plate,
                "date": dates,
                "pm2_5": values,
                "european_aqi": values * 2,
                "pm10": values,
                "nitrogen_dioxide": values,
                "ozone": values,
                "dust": 1.0,
                "temperature_mean": 10.0,
                "temperature_max": 14.0,
                "humidity_mean": 70.0,
                "precipitation_sum": 0.0,
                "wind_speed_mean": 5.0,
                "wind_u": 1.0,
                "wind_v": 1.0,
                "pressure_mean": 1000.0,
                "blh_mean": np.nan,  # the forecast API may not provide it
            }
        )
        observed = frame["date"] <= pd.Timestamp("2026-12-13")
        air = ["pm2_5", "european_aqi", "pm10", "nitrogen_dioxide", "ozone", "dust"]
        frame.loc[~observed, air] = np.nan
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def _bundle(daily: pd.DataFrame) -> dict[str, dict[str, object]]:
    from pipeline.build_features import build

    features = build(daily.assign(blh_mean=500.0))
    bundle = {}
    for target in TARGETS:
        for horizon in HORIZONS:
            rows = make_rows(features, target, horizon)
            imputer = TrainOnlyImputer().fit(rows.x, rows.meta)
            x = imputer.transform(rows.x, rows.meta)
            model = RandomForestRegressor(n_estimators=5, random_state=42).fit(x, rows.y)
            bundle[f"{target}_h{horizon}"] = {
                "random_forest": model,
                "imputer": imputer,
                "columns": list(x.columns),
                "interval": (-2.0, 3.0),
            }
    return bundle


def test_live_forecast_covers_every_city_target_and_horizon() -> None:
    daily = _daily(81)  # 2026-10-01 to 2026-12-20
    rows = forecast_rows(daily, _bundle(daily), date(2026, 12, 13))
    assert len(rows) == 2 * len(TARGETS) * len(HORIZONS)
    assert set(rows["kind"]) == {"live"} and set(rows["model"]) == {"random_forest"}
    first = rows[(rows["plate"] == 6) & (rows["target"] == "pm2_5")].sort_values("horizon")
    assert first["target_date"].tolist() == [date(2026, 12, 13 + h) for h in HORIZONS]
    assert (rows["value"] >= 0).all()
    assert np.allclose(rows["high"] - rows["value"], 3.0)


def test_no_forecast_without_todays_value() -> None:
    daily = _daily(81)
    daily.loc[daily["date"] == pd.Timestamp("2026-12-13"), "pm2_5"] = np.nan
    rows = forecast_rows(daily, _bundle(daily), date(2026, 12, 13))
    assert set(rows["target"]) == {"european_aqi"}


def test_hours_with_every_pollutant_at_zero_are_dropped() -> None:
    from pipeline.clean import POLLUTANTS

    air = pd.DataFrame({"plate": 34, "time": pd.date_range("2026-12-14", periods=3, freq="h")})
    for column in POLLUTANTS:
        air[column] = [5.0, 0.0, 0.0]
    air.loc[2, "ozone"] = 0.5  # one pollutant above zero: a real hour
    assert drop_outages(air)["time"].dt.hour.tolist() == [0, 2]


def test_live_forecast_starts_from_the_last_day_with_air_quality() -> None:
    daily = _daily(81)  # air quality up to 2026-12-13
    assert latest_origin(daily, date(2026, 12, 14)) == date(2026, 12, 13)
    assert latest_origin(daily, date(2026, 12, 16)) == date(2026, 12, 13)
