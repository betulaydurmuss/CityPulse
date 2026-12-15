from itertools import combinations

import numpy as np
import pandas as pd
import pytest

from ml.rules.apriori import frequent_itemsets, measure, prune_redundant, rules
from ml.rules.items import baskets, thresholds


def _random_baskets(seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    data = rng.random((400, 6)) < [0.6, 0.5, 0.4, 0.3, 0.2, 0.5]
    return pd.DataFrame(data, columns=list("abcdef"))


def test_apriori_finds_exactly_the_itemsets_brute_force_finds() -> None:
    frame = _random_baskets()
    found = frequent_itemsets(frame, min_support=0.05, max_length=4)
    expected = {}
    for size in range(1, 5):
        for combo in combinations(frame.columns, size):
            support = frame[list(combo)].all(axis=1).mean()
            if support >= 0.05:
                expected[frozenset(combo)] = support
    assert found.keys() == expected.keys()
    for itemset, support in expected.items():
        assert found[itemset] == pytest.approx(support)


def test_rule_measures_follow_their_definitions() -> None:
    frame = pd.DataFrame(
        {"wind": [1, 1, 1, 1, 0, 0, 0, 0], "dirty": [1, 1, 1, 0, 1, 0, 0, 0]}, dtype=bool
    )
    table = rules(frequent_itemsets(frame, 0.1), 0.0, consequents=["dirty"])
    row = table.iloc[0]
    assert row["antecedent"] == ("wind",) and row["consequent"] == "dirty"
    assert row["support"] == pytest.approx(3 / 8)
    assert row["confidence"] == pytest.approx(3 / 4)
    assert row["lift"] == pytest.approx((3 / 4) / (4 / 8))
    assert measure(frame, ["wind"], "dirty")["confidence"] == pytest.approx(3 / 4)


def test_outcomes_never_stand_on_the_left() -> None:
    frame = _random_baskets(1)
    table = rules(frequent_itemsets(frame, 0.02), 0.0, consequents=["e", "f"])
    assert set(table["consequent"]) <= {"e", "f"}
    assert not any({"e", "f"} & set(a) for a in table["antecedent"])


def test_a_condition_that_adds_nothing_is_pruned() -> None:
    table = pd.DataFrame(
        {
            "antecedent": [("a",), ("a", "b"), ("a", "c")],
            "consequent": ["z", "z", "z"],
            "support": [0.2, 0.1, 0.1],
            "confidence": [0.6, 0.55, 0.7],
            "lift": [1.2, 1.1, 1.4],
        }
    )
    kept = prune_redundant(table)
    assert [tuple(a) for a in kept["antecedent"]] == [("a",), ("a", "c")]


def test_weather_items_are_relative_to_each_city() -> None:
    days = pd.DataFrame(
        {
            "plate": [1] * 4 + [2] * 4,
            "wind_speed_mean": [1.0, 2.0, 3.0, 4.0, 10.0, 20.0, 30.0, 40.0],
            "blh_mean": np.nan,
            "dust": 1.0,
            "humidity_mean": 50.0,
            "precipitation_sum": 0.0,
            "temperature_mean": 10.0,
            "is_heating_season": False,
            "is_weekend": False,
            "is_holiday": False,
            "pm2_5": 5.0,
            "pm10": 10.0,
            "european_aqi": 20.0,
        }
    )
    items = baskets(days, thresholds(days))
    # The calmest day of each city is low wind, whatever its absolute speed.
    assert items["wind_low"].tolist() == [True, False, False, False] * 2
    assert not items["blh_low"].any()  # a missing value never sets an item
    assert items["clean_day"].all()
