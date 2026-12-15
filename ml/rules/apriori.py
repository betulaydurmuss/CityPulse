"""Apriori: frequent itemsets and association rules on a boolean basket table.

Rows are transactions (one city-day each), columns are items, a cell is True
when the transaction holds the item. The search is level-wise (Agrawal and
Srikant, 1994): frequent itemsets of size k are joined into candidates of
size k + 1, a candidate is dropped when any of its k-subsets is infrequent
(the Apriori property), and the survivors are counted against the data.

For a rule A -> B:

- support    = P(A and B), the share of transactions that hold both;
- confidence = P(B | A) = support(A and B) / support(A);
- lift       = confidence / P(B). Above 1, A makes B more likely than it is
  on an average day; 1 means A tells nothing about B.
"""

from collections.abc import Iterable
from itertools import combinations

import numpy as np
import pandas as pd

Itemset = frozenset[str]


def _support(baskets: np.ndarray, columns: list[int]) -> float:
    return float(baskets[:, columns].all(axis=1).mean())


def frequent_itemsets(
    baskets: pd.DataFrame, min_support: float, max_length: int = 4
) -> dict[Itemset, float]:
    """Every itemset whose support is at least ``min_support``."""
    items = list(baskets.columns)
    matrix = baskets.to_numpy(dtype=bool)
    position = {item: i for i, item in enumerate(items)}

    level: dict[Itemset, float] = {}
    for item in items:
        support = _support(matrix, [position[item]])
        if support >= min_support:
            level[frozenset([item])] = support
    found = dict(level)

    size = 1
    while level and size < max_length:
        size += 1
        previous = list(level)
        candidates: set[Itemset] = set()
        for i, first in enumerate(previous):
            for second in previous[i + 1 :]:
                union = first | second
                if len(union) != size:
                    continue
                # Apriori property: every subset of a frequent set is frequent.
                if all(frozenset(sub) in level for sub in combinations(union, size - 1)):
                    candidates.add(union)
        level = {}
        for candidate in candidates:
            support = _support(matrix, [position[item] for item in candidate])
            if support >= min_support:
                level[candidate] = support
        found.update(level)
    return found


def rules(
    itemsets: dict[Itemset, float],
    min_confidence: float,
    consequents: Iterable[str] | None = None,
) -> pd.DataFrame:
    """Rules A -> {b} with a single item on the right. With ``consequents``
    only those items may stand on the right and none of them on the left, so
    every rule reads as conditions leading to an outcome."""
    allowed = set(consequents) if consequents is not None else None
    rows = []
    for itemset, support in itemsets.items():
        if len(itemset) < 2:
            continue
        for consequent in itemset:
            if allowed is not None and consequent not in allowed:
                continue
            antecedent = itemset - {consequent}
            if allowed is not None and antecedent & allowed:
                continue
            confidence = support / itemsets[antecedent]
            if confidence < min_confidence:
                continue
            rows.append(
                {
                    "antecedent": tuple(sorted(antecedent)),
                    "consequent": consequent,
                    "support": support,
                    "confidence": confidence,
                    "lift": confidence / itemsets[frozenset([consequent])],
                }
            )
    columns = ["antecedent", "consequent", "support", "confidence", "lift"]
    frame = pd.DataFrame(rows, columns=columns)
    return frame.sort_values(["lift", "confidence"], ascending=False, ignore_index=True)


def measure(baskets: pd.DataFrame, antecedent: Iterable[str], consequent: str) -> dict[str, float]:
    """Support, confidence and lift of one rule on other data, such as a
    later period, to see whether it holds outside the data it came from."""
    left = baskets[list(antecedent)].all(axis=1)
    both = left & baskets[consequent]
    base = float(baskets[consequent].mean())
    confidence = float(both.sum() / left.sum()) if left.any() else float("nan")
    return {
        "support": float(both.mean()),
        "confidence": confidence,
        "lift": confidence / base if base else float("nan"),
        "rows": int(left.sum()),
    }


def prune_redundant(found: pd.DataFrame) -> pd.DataFrame:
    """Keep a rule only if it is more confident than every rule with the
    same consequent and a smaller antecedent: adding a condition must add
    something, or the longer rule is redundant."""
    lefts: list[tuple[str, ...]] = [tuple(a) for a in found["antecedent"]]
    rights: list[str] = [str(c) for c in found["consequent"]]
    confidences: list[float] = [float(c) for c in found["confidence"]]
    best = {
        (right, frozenset(left)): conf
        for left, right, conf in zip(lefts, rights, confidences, strict=True)
    }
    keep = []
    for left, right, conf in zip(lefts, rights, confidences, strict=True):
        shorter = [
            best[(right, frozenset(sub))]
            for size in range(1, len(left))
            for sub in combinations(left, size)
            if (right, frozenset(sub)) in best
        ]
        keep.append(all(conf > value for value in shorter))
    return found[keep].reset_index(drop=True)
