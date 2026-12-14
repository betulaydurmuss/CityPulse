# Model card: province clustering

Trained 2026-12-14 with `python -m ml.clustering`.

## Task

Group Turkey's 81 provinces by how life there looks in the data, so each pilot city can be shown with the provinces it resembles. Clustering runs on all 81 provinces because six points are too few for the elbow or silhouette to mean anything.

## Data

`data/processed/provinces.parquet`: population density (TÜİK 2025), annual pollutant means and the share of clean-air days at each capital (CAMS 2025), facilities per 100,000 people, transit stops per km² and green space per person (OpenStreetMap). The Provincial Life Index (2015) is not in this run: it is ten years older than the other inputs.

## Preparation

- 21 candidate indicators; 18 used.
- log(1+x) on 18 indicators with skewness above 1.0.
- Dropped for correlation above 0.9: pm2_5_mean (r = +0.98 with pm10_mean); pm10_mean (r = -0.96 with good_aqi_day_share); cafe_per_100k (r = +0.94 with restaurant_per_100k).
- Dropped for one dominant value: none.
- StandardScaler: mean 0, standard deviation 1.

## Choosing k

K-Means with k-means++, n_init = 20, random_state = 42, k = 2…8. Ward clustering on the same matrix for comparison; ARI is the adjusted Rand index between the two partitions.

| k | inertia | silhouette | davies_bouldin | ward_silhouette | ari_kmeans_ward |
| --- | --- | --- | --- | --- | --- |
| 2 | 1166.423 | 0.166 | 1.916 | 0.141 | 0.084 |
| 3 | 991.496 | 0.161 | 1.709 | 0.162 | 0.571 |
| 4 | 864.686 | 0.158 | 1.551 | 0.133 | 0.390 |
| 5 | 787.829 | 0.135 | 1.631 | 0.127 | 0.275 |
| 6 | 737.340 | 0.128 | 1.622 | 0.123 | 0.498 |
| 7 | 696.550 | 0.139 | 1.601 | 0.122 | 0.515 |
| 8 | 651.387 | 0.148 | 1.499 | 0.124 | 0.689 |

Elbow (kneed): k = 4. Best silhouette: k = 2. Best Davies-Bouldin: k = 8. Interpretable range: 3-6.

**Chosen k = 4** (criteria disagree; best combined silhouette and Davies-Bouldin rank for k in 3-6). Silhouette 0.158, Davies-Bouldin 1.551; Ward reaches silhouette 0.133 and agrees with K-Means at ARI 0.390.

## Cluster profiles

Centroids back in original units (density per km², pollutants in µg/m³, facilities per 100,000 people). Each cluster is named after the two indicators whose centroid lies furthest from the national mean.

| indicator | 0: high transit stop density, high population density | 1: low CO, high share of clean-air days | 2: high museums per person, high restaurants per person | 3: low share of clean-air days, high SO₂ |
| --- | --- | --- | --- | --- |
| density | 574.25 | 43.00 | 63.26 | 120.50 |
| nitrogen_dioxide_mean | 23.02 | 3.02 | 4.80 | 7.49 |
| ozone_mean | 54.58 | 70.14 | 67.77 | 67.23 |
| sulphur_dioxide_mean | 16.18 | 2.26 | 2.90 | 6.22 |
| carbon_monoxide_mean | 215.42 | 137.71 | 152.36 | 169.89 |
| good_aqi_day_share | 0.37 | 0.90 | 0.83 | 0.58 |
| hospital_per_100k | 2.36 | 2.58 | 3.14 | 2.10 |
| school_per_100k | 20.99 | 18.88 | 27.22 | 18.31 |
| university_per_100k | 1.25 | 0.95 | 1.85 | 0.61 |
| library_per_100k | 1.39 | 0.44 | 1.19 | 0.52 |
| museum_per_100k | 1.29 | 0.41 | 1.84 | 0.67 |
| theatre_per_100k | 1.20 | 0.17 | 0.99 | 0.35 |
| cinema_per_100k | 0.39 | 0.12 | 0.36 | 0.26 |
| restaurant_per_100k | 30.81 | 6.94 | 31.46 | 10.77 |
| park_per_100k | 41.86 | 17.78 | 34.90 | 23.87 |
| historic_per_100k | 3.37 | 18.58 | 13.94 | 6.44 |
| transit_stops_per_km2 | 0.74 | 0.00 | 0.04 | 0.03 |
| green_m2_per_person | 3.82 | 2.24 | 2.60 | 2.77 |
| provinces | 5.00 | 30.00 | 23.00 | 23.00 |

- **0: high transit stop density, high population density** (5): Ankara, İstanbul, İzmir, Kocaeli, Yalova
- **1: low CO, high share of clean-air days** (30): Adıyaman, Afyonkarahisar, Ağrı, Aksaray, Ardahan, Bayburt, Bilecik, Bingöl, Bitlis, Çankırı, Erzincan, Erzurum, Giresun, Gümüşhane, Hakkari, Iğdır, Karaman, Kars, Kilis, Kırşehir, Muş, Niğde, Ordu, Rize, Siirt, Şırnak, Tokat, Tunceli, Van, Yozgat
- **2: high museums per person, high restaurants per person** (23): Amasya, Antalya, Artvin, Balıkesir, Bartın, Bolu, Burdur, Çanakkale, Düzce, Edirne, Eskişehir, Isparta, Kastamonu, Kırklareli, Kütahya, Malatya, Muğla, Nevşehir, Sinop, Sivas, Tekirdağ, Trabzon, Uşak
- **3: low share of clean-air days, high SO₂** (23): Adana, Aydın, Batman, Bursa, Çorum, Denizli, Diyarbakır, Elazığ, Gaziantep, Hatay, Kahramanmaraş, Karabük, Kayseri, Kırıkkale, Konya, Manisa, Mardin, Mersin, Osmaniye, Sakarya, Samsun, Şanlıurfa, Zonguldak

## PCA

Two components explain 32.7% and 21.3% of the variance (54.0% together).

- PC1: CO (+0.36), NO₂ (+0.35), SO₂ (+0.33), population density (+0.32)
- PC2: libraries per person (+0.36), universities per person (+0.35), museums per person (+0.34), schools per person (+0.34)

## Pilot cities

| City | Cluster | Five most similar provinces (Euclidean, standardised) |
| --- | --- | --- |
| İstanbul | 0 | Kocaeli, İzmir, Ankara, Yalova, Sakarya |
| Ankara | 0 | İzmir, Yalova, Kocaeli, Sakarya, Eskişehir |
| İzmir | 0 | Ankara, Kocaeli, Mersin, Yalova, Adana |
| Bursa | 3 | Gaziantep, Manisa, Adana, Diyarbakır, Mersin |
| Antalya | 2 | Muğla, Denizli, Aydın, Trabzon, Balıkesir |
| Eskişehir | 2 | Isparta, Konya, Bolu, Çorum, Denizli |

## Limitations

- Silhouette peaks at 0.17 across k = 2…8: provinces form a continuum more than separate groups. Clusters summarise that continuum; they are not natural kinds.
- Air quality is modelled (CAMS, about 11 km) at one point per province.
- OpenStreetMap counts reflect mapping effort as well as facilities.
