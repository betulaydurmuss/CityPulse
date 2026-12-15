"""Mine association rules between weather, calendar and air quality:
``python -m ml.rules``.

Each city-day of the 81 provinces is a basket. Apriori finds the frequent
itemsets on the days before the forecast test period; rules lead from
conditions to one air quality outcome. Every reported rule is then measured
again on the later days, which the mining never saw.

Writes ``reports/association_rules.csv``, ``data/processed/association_rules.parquet``
and ``reports/model_card_rules.md``.
"""

import argparse
import logging
from datetime import date

import pandas as pd

from ml.forecasting.dataset import TEST_START
from ml.rules.apriori import frequent_itemsets, measure, prune_redundant, rules
from ml.rules.items import (
    AQI_MODERATE,
    CLEAN_PM25,
    LABELS,
    OUTCOMES,
    PM10_WHO_DAILY,
    PM25_WHO_DAILY,
    baskets,
    thresholds,
)
from pipeline.config import PROCESSED, REPORTS

log = logging.getLogger(__name__)
MIN_SUPPORT = 0.005
MIN_CONFIDENCE = 0.4
MAX_LENGTH = 4
TOP = 5


def mine(days: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, pd.DataFrame]]:
    before, after = days[days["date"] < TEST_START], days[days["date"] >= TEST_START]
    limits = thresholds(before)
    train, check = baskets(before, limits), baskets(after, limits)
    itemsets = frequent_itemsets(train, MIN_SUPPORT, MAX_LENGTH)
    found = prune_redundant(rules(itemsets, MIN_CONFIDENCE, OUTCOMES))
    later = pd.DataFrame(
        [
            measure(check, list(left), str(right))
            for left, right in zip(found["antecedent"], found["consequent"], strict=True)
        ]
    ).add_prefix("check_")
    found = pd.concat([found, later], axis=1)
    found["antecedent_tr"] = [" + ".join(LABELS[i][1] for i in a) for a in found["antecedent"]]
    found["consequent_tr"] = [LABELS[c][1] for c in found["consequent"]]
    log.info("rules: %d frequent itemsets, %d rules after pruning", len(itemsets), len(found))
    info = {
        "items": pd.DataFrame(
            {
                "item": [LABELS[c][0] for c in train.columns],
                "support_mining": train.mean().to_numpy(),
                "support_check": check.mean().to_numpy(),
            }
        ),
        "counts": pd.DataFrame(
            {
                "period": ["mining", "check"],
                "baskets": [len(train), len(check)],
                "itemsets": [len(itemsets), None],
            }
        ),
    }
    return found, info


def _table(frame: pd.DataFrame, fmt: str = "{:.3f}") -> list[str]:
    header = list(map(str, frame.columns))
    lines = ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header)]
    for row in frame.itertuples(index=False):
        cells = [fmt.format(v) if isinstance(v, float) else str(v) for v in row]
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def model_card(found: pd.DataFrame, info: dict[str, pd.DataFrame]) -> str:
    counts = info["counts"]
    sections = []
    held = []
    for outcome in OUTCOMES:
        top = found[found["consequent"] == outcome].head(TOP)
        if top.empty:
            sections += [
                f"### Then: {LABELS[outcome][0]}",
                "",
                "No rule reaches the thresholds.",
                "",
            ]
            continue
        held.append(top)
        view = pd.DataFrame(
            {
                "if": [" + ".join(LABELS[i][0] for i in a) for a in top["antecedent"]],
                "support": top["support"],
                "confidence": top["confidence"],
                "lift": top["lift"],
                "confidence later": top["check_confidence"],
                "lift later": top["check_lift"],
            }
        )
        sections += [f"### Then: {LABELS[outcome][0]}", "", *_table(view), ""]
    reported = pd.concat(held)
    keeps = int((reported["check_lift"] > 1).sum())
    best = found.iloc[0]
    items = info["items"].sort_values("support_mining", ascending=False)
    return "\n".join(
        [
            "# Model card: association rules",
            "",
            f"Mined {date.today()} with `python -m ml.rules`.",
            "",
            "## Task",
            "",
            "Find which combinations of weather and calendar conditions go together with "
            "polluted or clean days, as readable if-then rules. Apriori is descriptive: a "
            "rule says what occurs together, not what causes what.",
            "",
            f"- **Strongest rule:** {' + '.join(LABELS[i][0] for i in best['antecedent'])} → "
            f"{LABELS[best['consequent']][0]} (confidence {best['confidence']:.2f}, "
            f"lift {best['lift']:.2f}).",
            f"- **The rules hold on later data:** {keeps} of the {len(reported)} reported rules "
            "still have lift above 1 on the days after the mining period.",
            "",
            "## Data",
            "",
            f"One basket per city-day for the 81 provinces: {int(counts['baskets'][0]):,} days "
            f"before {TEST_START.date()} for mining, {int(counts['baskets'][1]):,} days from then "
            "on to check the rules (the same split as the forecast).",
            "",
            "Weather items are relative to each city, with thresholds learned on the mining "
            "period: low wind and low boundary layer are the city's lowest quarter of days, "
            "strong wind and humid days its highest quarter, dust transport its highest tenth. "
            "Rain is at least 1 mm, cold below 5 °C, hot at least 25 °C. Outcomes use fixed "
            f"health thresholds: PM2.5 ≥ {PM25_WHO_DAILY:g} µg/m³ and PM10 ≥ "
            f"{PM10_WHO_DAILY:g} µg/m³ (WHO 2021 24-hour guidelines), European AQI ≥ "
            f"{AQI_MODERATE:g}, and a clean day with PM2.5 < {CLEAN_PM25:g} µg/m³.",
            "",
            "Share of baskets holding each item:",
            "",
            *_table(items),
            "",
            "## Method",
            "",
            f"- Apriori, written in `ml/rules/apriori.py`: minimum support {MIN_SUPPORT}, "
            f"itemsets of up to {MAX_LENGTH} items; {int(counts['itemsets'][0]):,} frequent "
            "itemsets.",
            f"- Rules with one outcome on the right and only conditions on the left, minimum "
            f"confidence {MIN_CONFIDENCE}.",
            "- A longer rule is kept only if it is more confident than every shorter rule "
            "inside it with the same outcome; otherwise the extra condition adds nothing.",
            "- Support = P(conditions and outcome); confidence = P(outcome | conditions); "
            "lift = confidence / P(outcome).",
            "",
            f"## Strongest rules per outcome ({len(found)} rules in all)",
            "",
            'Sorted by lift. "Later" columns measure the same rule on the check period.',
            "",
            *sections,
            "## Limitations",
            "",
            "- Air quality is the CAMS model, at one point per province; rules describe the "
            "CAMS series, not roadside stations.",
            "- The check period runs from June to November: few heating-season days, so "
            "winter rules are checked on November only.",
            "- Days are not independent: an episode of several stagnant days counts several "
            "times, which raises support without adding independent evidence.",
            "- Lift shows co-occurrence. Low wind and pollution share a cause (a stable "
            "high-pressure system); the rule does not separate them.",
            "",
        ]
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    days = pd.read_parquet(PROCESSED / "features_daily.parquet")
    found, info = mine(days)
    found.to_parquet(PROCESSED / "association_rules.parquet", index=False)
    export = found.assign(antecedent=[" + ".join(a) for a in found["antecedent"]])
    export.to_csv(REPORTS / "association_rules.csv", index=False, float_format="%.4f")
    (REPORTS / "model_card_rules.md").write_text(model_card(found, info), encoding="utf-8")
    log.info("wrote %s", REPORTS / "model_card_rules.md")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    main()
