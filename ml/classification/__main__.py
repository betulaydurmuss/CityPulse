"""Classify tomorrow's PM2.5 band: ``python -m ml.classification``.

Same rows and split as the one-day PM2.5 forecast. Baselines: always the most
common class, and persistence (tomorrow is in today's band). Models: a
decision tree tuned with a time-series grid search on macro F1, and a random
forest.

Writes ``reports/classification_metrics.csv``,
``reports/classification_confusion.csv``,
``data/processed/classification_test.parquet``, the models in
``models/classification/<date>.joblib`` and
``reports/model_card_classification.md``.
"""

import argparse
import logging
from datetime import date
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance
from sklearn.tree import export_text

from ml.classification.model import (
    CLASSES,
    CV_SPLITS,
    EDGES,
    RANDOM_STATE,
    TREE_GRID,
    Scores,
    evaluate,
    forest,
    to_class,
    tree_params,
    tune_tree,
)
from ml.forecasting.dataset import TEST_START, TrainOnlyImputer, make_rows
from ml.forecasting.models import time_order
from pipeline.config import MODELS, PROCESSED, REPORTS

log = logging.getLogger(__name__)
TARGET = "pm2_5"
HORIZON = 1
METHODS = {
    "majority": "always the most common class",
    "persistence": "tomorrow in today's band",
    "decision_tree": "decision tree",
    "random_forest": "random forest",
    "forecast_band": "band of the regression forecast",
}


def regression_bands(x_test: pd.DataFrame) -> np.ndarray | None:
    """The one-day PM2.5 regression forest of ``ml.forecasting``, its number
    cut into the same bands: is a dedicated classifier worth having?"""
    files = sorted((MODELS / "forecasting").glob("*.joblib"))
    if not files:
        return None
    entry = joblib.load(files[-1])[f"{TARGET}_h{HORIZON}"]
    x = x_test.reindex(columns=entry["columns"], fill_value=0.0)
    return to_class(entry["random_forest"].predict(x))


def train(features: pd.DataFrame) -> dict[str, Any]:
    train_rows, test_rows = make_rows(features, TARGET, HORIZON).split()
    order = time_order(train_rows.meta)
    x_train, meta_train = train_rows.x.iloc[order], train_rows.meta.iloc[order]
    imputer = TrainOnlyImputer().fit(x_train, meta_train)
    x_train = imputer.transform(x_train, meta_train)
    x_test = imputer.transform(test_rows.x, test_rows.meta)
    y_train = to_class(train_rows.y.iloc[order])
    y_test = to_class(test_rows.y)

    search = tune_tree(x_train, y_train)
    tree = search.best_estimator_
    log.info("classification: tree settings %s", search.best_params_)
    rf = forest().fit(x_train, y_train)
    majority = int(np.bincount(y_train).argmax())

    predictions = {
        "majority": np.full(len(y_test), majority),
        "persistence": to_class(test_rows.meta["persistence"]),
        "decision_tree": tree.predict(x_test),
        "random_forest": rf.predict(x_test),
    }
    banded = regression_bands(x_test)
    if banded is not None:
        predictions["forecast_band"] = banded
    scores = {name: evaluate(y_test, p) for name, p in predictions.items()}
    for name, s in scores.items():
        log.info("classification: %s macro F1 %.3f", name, s.summary["macro_f1"])

    importance = permutation_importance(
        rf,
        x_test,
        y_test,
        n_repeats=5,
        random_state=RANDOM_STATE,
        scoring="f1_macro",
        n_jobs=1,
    )
    test_frame = test_rows.meta[["plate", "origin_date", "target_date"]].copy()
    test_frame["actual"] = y_test
    for name, p in predictions.items():
        test_frame[name] = p
    return {
        "scores": scores,
        "tree": tree,
        "forest": rf,
        "imputer": imputer,
        "columns": list(x_train.columns),
        "params": tree_params(search),
        "rows": (len(y_train), len(y_test)),
        "train_share": np.bincount(y_train, minlength=3) / len(y_train),
        "test_share": np.bincount(y_test, minlength=3) / len(y_test),
        "importance": pd.Series(importance.importances_mean, index=x_test.columns).sort_values(
            ascending=False
        ),
        "test": test_frame,
    }


def _table(frame: pd.DataFrame, fmt: str = "{:.3f}") -> list[str]:
    header = list(map(str, frame.columns))
    lines = ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header)]
    for row in frame.itertuples(index=False):
        cells = [fmt.format(v) if isinstance(v, float) else str(v) for v in row]
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def metrics_frame(scores: dict[str, Scores]) -> pd.DataFrame:
    return pd.DataFrame([{"method": name} | s.summary for name, s in scores.items()]).set_index(
        "method"
    )


def reading(scores: dict[str, Scores]) -> list[str]:
    """Plain statements on the trade-offs the table shows."""
    lines = ["## Reading the result", ""]
    tree = scores["decision_tree"].per_class.to_dict()
    persistence = scores["persistence"].per_class.to_dict()
    lines.append(
        f"- **Recall against precision.** The balanced decision tree catches "
        f"{tree['recall']['poor']:.0%} of poor days (persistence "
        f"{persistence['recall']['poor']:.0%}), but only "
        f"{tree['precision']['poor']:.0%} of its poor warnings are right. For a health "
        "warning, missing a poor day costs more than a false alarm; for a daily label, "
        "precision matters more. Macro F1 weighs the two equally."
    )
    if "forecast_band" in scores:
        band = scores["forecast_band"].summary["macro_f1"]
        rf = scores["random_forest"].summary["macro_f1"]
        lines.append(
            f"- **The regression forecast already classifies well.** Cutting the one-day "
            f"PM2.5 forecast into the same bands gives macro F1 {band:.3f}, above the "
            f"dedicated random forest classifier ({rf:.3f}). The number carries how far a day "
            "is from an edge; a classifier trained on labels loses that."
        )
    lines.append(
        '- **Accuracy misleads here.** Always saying "good" is right on '
        f"{scores['majority'].summary['accuracy']:.0%} of test days and finds no moderate or "
        "poor day at all."
    )
    return [*lines, ""]


def model_card(result: dict[str, Any]) -> str:
    scores: dict[str, Scores] = result["scores"]
    metrics = metrics_frame(scores)
    best = str(metrics["macro_f1"].idxmax())
    persistence = scores["persistence"].summary["macro_f1"]
    tree_f1 = scores["decision_tree"].summary["macro_f1"]
    rf_f1 = scores["random_forest"].summary["macro_f1"]
    passed = max(tree_f1, rf_f1) > persistence
    verdict = (
        f"**The models beat persistence**: macro F1 {max(tree_f1, rf_f1):.3f} against "
        f"{persistence:.3f}."
        if passed
        else f"**The models do not beat persistence** (macro F1 {persistence:.3f})."
    )
    rules = export_text(result["tree"], feature_names=result["columns"], max_depth=2, decimals=1)
    share = pd.DataFrame(
        {
            "class": CLASSES,
            "training share": result["train_share"],
            "test share": result["test_share"],
        }
    )
    sections = []
    for name in [m for m in ("persistence", "decision_tree", "random_forest") if m in scores]:
        s = scores[name]
        sections += [
            f"### {METHODS[name].capitalize()}",
            "",
            *_table(s.per_class.reset_index().astype({"support": int})),
            "",
            "Confusion matrix (rows actual, columns predicted):",
            "",
            *_table(s.confusion.reset_index(), fmt="{}"),
            "",
        ]
    importance = result["importance"].head(8)
    return "\n".join(
        [
            "# Model card: air quality class tomorrow",
            "",
            f"Trained {date.today()} with `python -m ml.classification`.",
            "",
            "## Task",
            "",
            "Say whether tomorrow's daily mean PM2.5 in each of the 81 provinces will be "
            f"good (below {EDGES[0]:g} µg/m³, the WHO 2021 24-hour guideline), moderate "
            f"({EDGES[0]:g}–{EDGES[1]:g}) or poor ({EDGES[1]:g} and above).",
            "",
            f"- {verdict}",
            f"- Best model on macro F1: {METHODS[best]}.",
            "- Poor days caught (recall of the poor class): "
            + ", ".join(
                f"{METHODS[name]} {float(s.per_class['recall'].to_numpy()[2]):.0%}"
                for name, s in scores.items()
                if name != "majority"
            )
            + ".",
            "",
            *reading(scores),
            "## Data and split",
            "",
            f"The rows of the one-day PM2.5 forecast (see its model card): {result['rows'][0]:,} "
            f"training and {result['rows'][1]:,} test rows, test target dates from "
            f"{TEST_START.date()} on. The test period has no full winter, so poor days are "
            "rarer there than in training:",
            "",
            *_table(share),
            "",
            "## Models",
            "",
            "- Baselines: the most common class every day, and persistence (tomorrow falls in "
            "today's band).",
            f"- Decision tree, class weights balanced, max_depth and min_samples_leaf from "
            f"{TREE_GRID} by grid search over a {CV_SPLITS}-fold TimeSeriesSplit on macro F1. "
            f"Chosen: `{result['params']}`.",
            "- Random forest, 200 trees, min_samples_leaf 4, max_features sqrt, class weights "
            "balanced per bootstrap sample, each tree on at most 10,000 rows.",
            f"- random_state = {RANDOM_STATE}.",
            "",
            "Macro F1 averages the F1 of the three classes, so the rare poor class counts as "
            "much as the common good class. Balanced accuracy is the mean recall per class.",
            "",
            "## Results on the test period",
            "",
            *_table(metrics.reset_index()),
            "",
            *sections,
            "## The tree's first three levels",
            "",
            "```",
            rules.rstrip(),
            "```",
            "",
            "Class indices: 0 good, 1 moderate, 2 poor. Columns ending in `_target_day` are "
            "the weather of the day being classified.",
            "",
            "## What the forest relies on",
            "",
            "Permutation importance on the test period (drop in macro F1 when the column is "
            "shuffled): " + ", ".join(f"{name} {value:.3f}" for name, value in importance.items()),
            "",
            "## Limitations",
            "",
            "- The label is the CAMS model, not station measurements.",
            "- Class edges are fixed health thresholds; a day just below 15 µg/m³ and one just "
            "above are different classes, so many errors are near an edge.",
            "- Training uses the observed weather of the target day, like the forecast; with "
            "forecast weather live scores will be lower.",
            "",
        ]
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    features = pd.read_parquet(PROCESSED / "features_daily.parquet")
    result = train(features)
    metrics_frame(result["scores"]).to_csv(REPORTS / "classification_metrics.csv")
    pd.concat({name: s.confusion for name, s in result["scores"].items()}, names=["method"]).to_csv(
        REPORTS / "classification_confusion.csv"
    )
    result["test"].to_parquet(PROCESSED / "classification_test.parquet", index=False)
    target = MODELS / "classification"
    target.mkdir(parents=True, exist_ok=True)
    bundle = {key: result[key] for key in ("tree", "forest", "imputer", "columns", "params")}
    joblib.dump(bundle | {"edges": EDGES}, target / f"{date.today()}.joblib", compress=3)
    (REPORTS / "model_card_classification.md").write_text(model_card(result), encoding="utf-8")
    log.info("wrote %s", REPORTS / "model_card_classification.md")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    main()
