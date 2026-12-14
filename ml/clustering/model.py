"""K-Means on the 81 provinces, with Ward clustering and PCA alongside.

k is scanned from 2 to 8. Three criteria are read together: the elbow of the
inertia curve (found with kneed), the silhouette score (higher is better) and
the Davies-Bouldin index (lower is better). When they disagree the choice is
made by the rule in ``choose_k`` and the model card says so.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from kneed import KneeLocator
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, davies_bouldin_score, silhouette_score
from sklearn.metrics.pairwise import euclidean_distances

from ml.clustering.features import LABELS, Prepared, to_original_units

RANDOM_STATE = 42
K_RANGE = range(2, 9)
N_INIT = 20
# Fewer clusters than this cannot separate the six pilot cities in any
# useful way; more than this leaves clusters of one or two provinces.
INTERPRETABLE_K = range(3, 7)


def kmeans(k: int) -> KMeans:
    return KMeans(n_clusters=k, init="k-means++", n_init=N_INIT, random_state=RANDOM_STATE)


def scan(x: np.ndarray) -> pd.DataFrame:
    rows = []
    for k in K_RANGE:
        model = kmeans(k).fit(x)
        ward = AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(x)
        rows.append(
            {
                "k": k,
                "inertia": model.inertia_,
                "silhouette": silhouette_score(x, model.labels_),
                "davies_bouldin": davies_bouldin_score(x, model.labels_),
                "ward_silhouette": silhouette_score(x, ward),
                "ward_davies_bouldin": davies_bouldin_score(x, ward),
                "ari_kmeans_ward": adjusted_rand_score(model.labels_, ward),
                "smallest_cluster": int(np.bincount(model.labels_).min()),
            }
        )
    return pd.DataFrame(rows).set_index("k")


def elbow(metrics: pd.DataFrame) -> int | None:
    knee = KneeLocator(
        metrics.index, metrics["inertia"], curve="convex", direction="decreasing"
    ).knee
    return int(knee) if knee is not None else None


@dataclass
class KChoice:
    k: int
    elbow: int | None
    best_silhouette: int
    best_davies_bouldin: int
    reason: str


def choose_k(metrics: pd.DataFrame) -> KChoice:
    """Majority of the three criteria inside the interpretable range; with no
    majority, the k in that range with the best average rank on silhouette
    and Davies-Bouldin."""
    knee = elbow(metrics)
    best_sil = int(metrics.index[int(metrics["silhouette"].to_numpy().argmax())])
    best_db = int(metrics.index[int(metrics["davies_bouldin"].to_numpy().argmin())])
    votes = [k for k in (knee, best_sil, best_db) if k is not None and k in INTERPRETABLE_K]
    for k in sorted(set(votes)):
        if votes.count(k) >= 2:
            return KChoice(k, knee, best_sil, best_db, f"{votes.count(k)} of 3 criteria agree")
    window = metrics.loc[list(INTERPRETABLE_K)]
    rank = window["silhouette"].rank(ascending=False) + window["davies_bouldin"].rank()
    k = int(rank.index[int(rank.to_numpy().argmin())])
    return KChoice(
        k,
        knee,
        best_sil,
        best_db,
        "criteria disagree; best combined silhouette and Davies-Bouldin rank for k in 3-6",
    )


def name_cluster(centroid_z: pd.Series, language: int, top: int = 2) -> str:
    """Name a cluster after the indicators whose centroid sits furthest from
    the national mean. language 0 = English, 1 = Turkish."""
    strongest = centroid_z.abs().sort_values(ascending=False).index[:top]
    parts = []
    for feature in strongest:
        high = centroid_z[feature] > 0
        label = LABELS[feature][language]
        if language == 0:
            parts.append(f"{'high' if high else 'low'} {label}")
        else:
            parts.append(f"{label} {'yüksek' if high else 'düşük'}")
    return ", ".join(parts)


@dataclass
class ClusteringResult:
    k: int
    model: KMeans
    labels: pd.Series
    ward_labels: pd.Series
    profiles: pd.DataFrame
    profiles_z: pd.DataFrame
    names: pd.DataFrame
    pca: PCA
    coords: pd.DataFrame
    distances: pd.DataFrame


def fit(prepared: Prepared, k: int) -> ClusteringResult:
    x = prepared.scaled.to_numpy()
    index = prepared.scaled.index
    model = kmeans(k).fit(x)
    labels = pd.Series(model.labels_, index=index, name="cluster")
    ward = AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(x)

    profiles_z = pd.DataFrame(model.cluster_centers_, columns=prepared.features)
    profiles = to_original_units(prepared, model.cluster_centers_)
    profiles["provinces"] = np.bincount(model.labels_)
    names = pd.DataFrame(
        {
            "label_en": [name_cluster(profiles_z.iloc[c], 0) for c in range(k)],
            "label_tr": [name_cluster(profiles_z.iloc[c], 1) for c in range(k)],
        }
    )

    pca = PCA(n_components=2, random_state=RANDOM_STATE).fit(x)
    coords = pd.DataFrame(pca.transform(x), index=index, columns=["pc1", "pc2"])
    distances = pd.DataFrame(euclidean_distances(x), index=index, columns=index)
    return ClusteringResult(
        k,
        model,
        labels,
        pd.Series(ward, index=index, name="ward_cluster"),
        profiles,
        profiles_z,
        names,
        pca,
        coords,
        distances,
    )


def most_similar(distances: pd.DataFrame, n: int = 5) -> pd.DataFrame:
    rows = []
    for plate, row in distances.iterrows():
        nearest = row.drop(plate).nsmallest(n)
        for rank, (other, distance) in enumerate(nearest.items(), start=1):
            rows.append(
                {"plate": plate, "rank": rank, "similar_plate": other, "distance": distance}
            )
    return pd.DataFrame(rows)
