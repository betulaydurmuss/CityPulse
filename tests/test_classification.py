import numpy as np
import pytest

from ml.classification.model import CLASSES, evaluate, to_class


def test_bands_follow_the_who_edges() -> None:
    values = np.array([0.0, 14.9, 15.0, 24.9, 25.0, 80.0])
    assert to_class(values).tolist() == [0, 0, 1, 1, 2, 2]


def test_scores_count_each_class_equally() -> None:
    actual = np.array([0] * 8 + [1, 2])
    always_good = np.zeros(10, dtype=int)
    scores = evaluate(actual, always_good)
    assert scores.summary["accuracy"] == pytest.approx(0.8)
    # Accuracy looks fine, but two of three classes are never found.
    assert scores.summary["balanced_accuracy"] == pytest.approx(1 / 3)
    assert scores.summary["macro_f1"] == pytest.approx((2 * 0.8 / 1.8) / 3)


def test_confusion_matrix_has_actual_rows_and_predicted_columns() -> None:
    scores = evaluate(np.array([0, 1, 2, 2]), np.array([0, 2, 2, 1]))
    assert list(scores.confusion.index) == list(CLASSES)
    assert scores.confusion.loc["moderate", "poor"] == 1
    assert scores.confusion.loc["poor", "poor"] == 1
    assert scores.per_class.loc["poor", "recall"] == pytest.approx(0.5)
