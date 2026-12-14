import numpy as np
import pandas as pd
import pytest

from api.liveability import better_than, scale, score


def test_scale_flips_lower_is_better_and_handles_constants() -> None:
    values = pd.Series([10.0, 20.0, 30.0])
    assert scale(values, 1).tolist() == [0.0, 50.0, 100.0]
    assert scale(values, -1).tolist() == [100.0, 50.0, 0.0]
    assert scale(pd.Series([5.0, 5.0, np.nan]), 1).tolist()[:2] == [50.0, 50.0]


def test_scale_clips_outliers_to_the_5th_and_95th_percentiles() -> None:
    values = pd.Series([*range(20), 1000.0])
    clipped = scale(values, 1, clip=True)
    unclipped = scale(values, 1)
    # Without clipping the outlier squashes everyone else under 2 points.
    assert unclipped.iloc[19] < 2
    assert clipped.iloc[19] == pytest.approx(100.0)


def test_better_than_is_the_share_of_others_strictly_lower() -> None:
    result = better_than(pd.Series([1.0, 2.0, 2.0, 4.0, np.nan]))
    assert result.tolist()[:4] == pytest.approx([0.0, 100 / 3, 100 / 3, 100.0])
    assert np.isnan(result.iloc[4])


def _raw() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "museum_per_100k": [1.0, 2.0, 3.0, 4.0],
            "pm2_5_mean": [30.0, 20.0, 10.0, 40.0],
            "congestion_pct": [60.0, 40.0, 50.0, 10.0],
        },
        index=pd.Index([34, 6, 1, 2], name="plate"),
    )


def test_pilot_only_indicators_are_scaled_among_pilots() -> None:
    profile = score(_raw(), pilots=[34, 6])
    # Province 2's 10% congestion is ignored: it is not a pilot.
    assert profile.indicators.loc[34, "congestion_pct"] == 0.0
    assert profile.indicators.loc[6, "congestion_pct"] == 100.0
    assert np.isnan(profile.indicators.loc[2, "congestion_pct"])
    assert np.isnan(profile.dimensions.loc[2, "transport"])


def test_overall_is_the_weighted_mean_of_available_dimensions() -> None:
    profile = score(_raw(), pilots=[34, 6])
    dims = profile.dimensions.loc[1]
    assert profile.overall[1] == pytest.approx(dims[["environment", "social"]].mean())
    weighted = score(_raw(), pilots=[34, 6], weights={"environment": 3, "social": 1})
    expected = (3 * dims["environment"] + dims["social"]) / 4
    assert weighted.overall[1] == pytest.approx(expected)


def test_lower_pollution_scores_higher() -> None:
    profile = score(_raw(), pilots=[34, 6])
    environment = profile.dimensions["environment"]
    assert environment.idxmax() == 1
    assert environment.idxmin() == 2
    assert profile.indicator_percentiles.loc[1, "pm2_5_mean"] == 100.0
