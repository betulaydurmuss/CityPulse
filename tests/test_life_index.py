"""The hand-transcribed TÜİK Provincial Life Index 2015 table."""

import pandas as pd
import pytest

from api.load import LIFE_INDEX, LIFE_INDEX_YEAR, life_index_rows


@pytest.fixture(scope="module")
def table() -> pd.DataFrame:
    return pd.read_csv(LIFE_INDEX).set_index("plate")


def test_every_province_once_with_eleven_dimensions(table: pd.DataFrame) -> None:
    assert sorted(table.index) == list(range(1, 82))
    assert table.drop(columns="name").shape == (81, 11)
    values = table.drop(columns="name").to_numpy()
    assert ((values >= 0) & (values <= 1)).all()


@pytest.mark.parametrize(
    ("plate", "overall"),
    [(32, 0.6745), (54, 0.6737), (14, 0.6553), (49, 0.2765), (47, 0.2936), (4, 0.2975)],
)
def test_mean_of_dimensions_matches_the_published_overall_index(
    table: pd.DataFrame, plate: int, overall: float
) -> None:
    # TÜİK announced these overall values; the index is the plain mean of the 11 dimensions.
    assert table.drop(columns="name").loc[plate].mean() == pytest.approx(overall, abs=1e-4)


def test_published_dimension_extremes(table: pd.DataFrame) -> None:
    assert table["health"].idxmax() == 32  # Isparta, 0.8408
    assert table["education"].idxmax() == 62  # Tunceli
    assert table.loc[73, "education"] == pytest.approx(0.1634)  # Şırnak


def test_loader_rows() -> None:
    rows = life_index_rows()
    assert len(rows) == 81 * 11
    assert set(rows["year"]) == {LIFE_INDEX_YEAR}
    assert {"life_index_health", "life_index_education"} <= set(rows["indicator"])
    assert rows["indicator"].str.len().max() <= 40  # city_indicators.indicator is String(40)
