"""Cluster the 81 provinces: ``python -m ml.clustering``.

Writes ``data/processed/clusters.parquet`` (cluster, Ward cluster, PCA
coordinates per province), ``data/processed/similar_provinces.parquet`` (five
nearest provinces each), ``reports/clustering_metrics.csv``, the model in
``models/clustering/<date>.joblib`` and ``reports/model_card_clustering.md``.
"""

import argparse
import logging
from datetime import date

import joblib
import pandas as pd

from ml.clustering.features import CORRELATION_LIMIT, LABELS, SKEW_LIMIT, Prepared, prepare
from ml.clustering.model import (
    INTERPRETABLE_K,
    K_RANGE,
    N_INIT,
    RANDOM_STATE,
    ClusteringResult,
    KChoice,
    choose_k,
    fit,
    most_similar,
    scan,
)
from pipeline.config import CROSS_SECTION_YEAR, MODELS, PILOT_CITIES, PROCESSED, REPORTS
from pipeline.provinces import normalize

log = logging.getLogger(__name__)


def _md_table(frame: pd.DataFrame, floatfmt: str = "{:.3f}") -> list[str]:
    header = [str(frame.index.name or ""), *map(str, frame.columns)]
    lines = ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header)]
    for index, row in frame.iterrows():
        cells = [floatfmt.format(v) if isinstance(v, float) else str(v) for v in row]
        lines.append("| " + " | ".join([str(index), *cells]) + " |")
    return lines


def model_card(
    prepared: Prepared,
    metrics: pd.DataFrame,
    choice: KChoice,
    result: ClusteringResult,
    names: pd.Series,
    similar: pd.DataFrame,
) -> str:
    k = result.k
    row = metrics.loc[k]
    loadings = pd.DataFrame(
        result.pca.components_.T, index=prepared.features, columns=["pc1", "pc2"]
    )
    top_loadings = {
        pc: ", ".join(
            f"{LABELS[f][0]} ({loadings.loc[f, pc]:+.2f})"
            for f in loadings[pc].abs().sort_values(ascending=False).index[:4]
        )
        for pc in ("pc1", "pc2")
    }
    profiles = result.profiles.copy()
    labels_en = [str(label) for label in result.names["label_en"]]
    profiles.index = [f"{c}: {labels_en[c]}" for c in range(k)]
    profiles.index.name = "cluster"
    members = [
        f"- **{c}: {labels_en[c]}** ({(result.labels == c).sum()}): "
        + ", ".join(sorted(names[result.labels[result.labels == c].index], key=normalize))
        for c in range(k)
    ]
    pilots = []
    for plate in (city.plate for city in PILOT_CITIES):
        nearest = similar[similar["plate"] == plate].sort_values("rank")
        pilots.append(
            f"| {names[plate]} | {result.labels[plate]} | "
            + ", ".join(names[p] for p in nearest["similar_plate"])
            + " |"
        )
    dropped = "; ".join(f"{a} (r = {r:+.2f} with {b})" for a, b, r in prepared.dropped_correlated)
    shown = metrics[
        ["inertia", "silhouette", "davies_bouldin", "ward_silhouette", "ari_kmeans_ward"]
    ]
    return "\n".join(
        [
            "# Model card: province clustering",
            "",
            f"Trained {date.today()} with `python -m ml.clustering`.",
            "",
            "## Task",
            "",
            "Group Turkey's 81 provinces by how life there looks in the data, so each pilot city "
            "can be shown with the provinces it resembles. Clustering runs on all 81 provinces "
            "because six points are too few for the elbow or silhouette to mean anything.",
            "",
            "## Data",
            "",
            f"`data/processed/provinces.parquet`: population density (TÜİK {CROSS_SECTION_YEAR}), "
            f"annual pollutant means and the share of clean-air days at each capital (CAMS "
            f"{CROSS_SECTION_YEAR}), facilities per 100,000 people, transit stops per km² and "
            "green space per person (OpenStreetMap). The Provincial Life Index (2015) is "
            "not in this run.",
            "",
            "## Preparation",
            "",
            f"- {len(prepared.raw.columns)} candidate indicators; {len(prepared.features)} used.",
            f"- log(1+x) on {len(prepared.logged)} indicators with skewness above {SKEW_LIMIT}.",
            f"- Dropped for correlation above {CORRELATION_LIMIT}: {dropped or 'none'}.",
            f"- Dropped for one dominant value: {', '.join(prepared.dropped_dominant) or 'none'}.",
            "- StandardScaler: mean 0, standard deviation 1.",
            "",
            "## Choosing k",
            "",
            f"K-Means with k-means++, n_init = {N_INIT}, random_state = {RANDOM_STATE}, "
            f"k = {K_RANGE.start}…{K_RANGE.stop - 1}. Ward clustering on the same matrix for "
            "comparison; ARI is the adjusted Rand index between the two partitions.",
            "",
            *_md_table(shown),
            "",
            f"Elbow (kneed): k = {choice.elbow}. Best silhouette: k = {choice.best_silhouette}. "
            f"Best Davies-Bouldin: k = {choice.best_davies_bouldin}. Interpretable range: "
            f"{INTERPRETABLE_K.start}-{INTERPRETABLE_K.stop - 1}.",
            "",
            f"**Chosen k = {k}** ({choice.reason}). Silhouette {row['silhouette']:.3f}, "
            f"Davies-Bouldin {row['davies_bouldin']:.3f}; Ward reaches silhouette "
            f"{row['ward_silhouette']:.3f} and agrees with K-Means at ARI "
            f"{row['ari_kmeans_ward']:.3f}.",
            "",
            "## Cluster profiles",
            "",
            "Centroids back in original units (density per km², pollutants in µg/m³, "
            "facilities per 100,000 people). Each cluster is named after the two indicators "
            "whose centroid lies furthest from the national mean.",
            "",
            *_md_table(profiles.T.rename_axis("indicator"), "{:.2f}"),
            "",
            *members,
            "",
            "## PCA",
            "",
            f"Two components explain {result.pca.explained_variance_ratio_[0]:.1%} and "
            f"{result.pca.explained_variance_ratio_[1]:.1%} of the variance "
            f"({result.pca.explained_variance_ratio_.sum():.1%} together).",
            "",
            f"- PC1: {top_loadings['pc1']}",
            f"- PC2: {top_loadings['pc2']}",
            "",
            "## Pilot cities",
            "",
            "| City | Cluster | Five most similar provinces (Euclidean, standardised) |",
            "| --- | --- | --- |",
            *pilots,
            "",
            "## Limitations",
            "",
            f"- Silhouette peaks at {metrics['silhouette'].max():.2f} across k = "
            f"{K_RANGE.start}…{K_RANGE.stop - 1}: provinces form a continuum more than separate "
            "groups. Clusters summarise that continuum; they are not natural kinds.",
            "- Air quality is modelled (CAMS, about 11 km) at one point per province.",
            "- OpenStreetMap counts reflect mapping effort as well as facilities.",
            "",
        ]
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    table = pd.read_parquet(PROCESSED / "provinces.parquet")
    names = table.set_index("plate")["name"]
    prepared = prepare(table)
    metrics = scan(prepared.scaled.to_numpy())
    choice = choose_k(metrics)
    result = fit(prepared, choice.k)
    similar = most_similar(result.distances)

    clusters = pd.concat(
        [names, result.labels, result.ward_labels, result.coords], axis=1
    ).reset_index()
    clusters = clusters.merge(result.names, left_on="cluster", right_index=True)
    clusters["distance_to_centroid"] = [
        float(((prepared.scaled.loc[p] - result.profiles_z.loc[c]) ** 2).sum() ** 0.5)
        for p, c in zip(clusters["plate"], clusters["cluster"], strict=True)
    ]
    clusters.sort_values("plate").to_parquet(PROCESSED / "clusters.parquet", index=False)
    similar.to_parquet(PROCESSED / "similar_provinces.parquet", index=False)
    metrics.to_csv(REPORTS / "clustering_metrics.csv", float_format="%.4f", lineterminator="\n")

    target = MODELS / "clustering"
    target.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "scaler": prepared.scaler,
            "kmeans": result.model,
            "features": prepared.features,
            "logged": prepared.logged,
        },
        target / f"{date.today()}.joblib",
    )
    card = model_card(prepared, metrics, choice, result, names, similar)
    (REPORTS / "model_card_clustering.md").write_text(card, encoding="utf-8", newline="\n")
    log.info("clustering: k = %d (%s)", choice.k, choice.reason)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    main()
