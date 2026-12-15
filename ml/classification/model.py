"""Classify tomorrow's air as good, moderate or poor.

The regression forecast gives a number; people act on a category. The same
supervised rows as the one-day PM2.5 forecast are labelled with three bands
of the daily mean:

- good:     below 15 µg/m³, the WHO 2021 24-hour guideline;
- moderate: 15 to 25 µg/m³;
- poor:     25 µg/m³ and above (the WHO 2005 24-hour guideline).

Poor days are rare (about one in twenty), so the models weight classes by
the inverse of their frequency and are compared on macro F1, which gives
each class the same say, not on accuracy, which a model that always says
"good" already scores well on.
"""

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit
from sklearn.tree import DecisionTreeClassifier

RANDOM_STATE = 42
CLASSES = ("good", "moderate", "poor")
CLASSES_TR = ("iyi", "orta", "kötü")
EDGES = (15.0, 25.0)
CV_SPLITS = 5
TREE_GRID = {"max_depth": [3, 4, 5, 6, 8, 10], "min_samples_leaf": [20, 50, 100]}
MAX_TREE_ROWS = 10_000
N_JOBS = 4


def to_class(values: pd.Series | np.ndarray) -> np.ndarray:
    """0 = good, 1 = moderate, 2 = poor."""
    result: np.ndarray = np.digitize(np.asarray(values, dtype=float), EDGES)
    return result


def tune_tree(x: pd.DataFrame, y: np.ndarray) -> GridSearchCV:
    search = GridSearchCV(
        DecisionTreeClassifier(class_weight="balanced", random_state=RANDOM_STATE),
        TREE_GRID,
        cv=TimeSeriesSplit(n_splits=CV_SPLITS),
        scoring="f1_macro",
    )
    return search.fit(x, y)


def forest() -> RandomForestClassifier:
    return RandomForestClassifier(
        n_estimators=200,
        min_samples_leaf=4,
        max_features="sqrt",
        class_weight="balanced_subsample",
        max_samples=MAX_TREE_ROWS,
        n_jobs=N_JOBS,
        random_state=RANDOM_STATE,
    )


@dataclass
class Scores:
    summary: dict[str, float]
    per_class: pd.DataFrame
    confusion: pd.DataFrame


def evaluate(y: np.ndarray, prediction: np.ndarray) -> Scores:
    labels = list(range(len(CLASSES)))
    precision, recall, f1, support = precision_recall_fscore_support(
        y, prediction, labels=labels, zero_division=0
    )
    per_class = pd.DataFrame(
        {"precision": precision, "recall": recall, "f1": f1, "support": support},
        index=pd.Index(CLASSES, name="class"),
    )
    confusion = pd.DataFrame(
        confusion_matrix(y, prediction, labels=labels),
        index=pd.Index(CLASSES, name="actual"),
        columns=pd.Index(CLASSES, name="predicted"),
    )
    summary = {
        "accuracy": float(accuracy_score(y, prediction)),
        "balanced_accuracy": float(balanced_accuracy_score(y, prediction)),
        "macro_f1": float(f1_score(y, prediction, labels=labels, average="macro", zero_division=0)),
    }
    return Scores(summary, per_class, confusion)


def tree_params(search: GridSearchCV) -> dict[str, Any]:
    params: dict[str, Any] = search.best_params_
    return params
