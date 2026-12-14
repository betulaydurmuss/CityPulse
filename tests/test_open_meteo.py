from datetime import date

from pipeline.open_meteo import hourly_frame, year_chunks


def test_year_chunks_cover_the_period_without_overlap() -> None:
    chunks = list(year_chunks(date(2023, 6, 15), date(2025, 2, 1)))
    assert chunks == [
        (date(2023, 6, 15), date(2023, 12, 31)),
        (date(2024, 1, 1), date(2024, 12, 31)),
        (date(2025, 1, 1), date(2025, 2, 1)),
    ]


def test_hourly_frame_parses_times_as_utc_and_keeps_gaps() -> None:
    payload = {
        "hourly": {
            "time": ["2024-01-01T00:00", "2024-01-01T01:00"],
            "pm2_5": [12.5, None],
        }
    }
    frame = hourly_frame(payload, ["pm2_5"])
    assert str(frame["time"].dt.tz) == "UTC"
    assert frame["pm2_5"].isna().tolist() == [False, True]
