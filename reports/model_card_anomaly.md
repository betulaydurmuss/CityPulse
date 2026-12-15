# Model card: unusual air quality days

Trained 2026-12-15 with `python -m ml.anomaly`.

## Task

Flag days whose combination of pollutant levels is unusual for that city. There are no labels, so the result is judged by agreement between methods and by whether weather and dust explain the flagged days.

## Data

Measured daily means from the National Air Quality Monitoring Network (D2): fixed stations within 30 km of each provincial capital, averaged per city after the cleaning in `pipeline/preprocess_stations.py`. Pollutants reported on fewer than 60% of days are left out for that city; days missing any remaining pollutant are skipped. Each city's vector is standardised on its own.

## DBSCAN setup

min_samples = 2 × dimensions. eps is the k-distance just before the knee of the sorted k-distance curve (kneed, k = min_samples), so the first day past the bend is already outside eps.

| city | days | pollutants | min_samples | eps | anomalies | rate |
| --- | --- | --- | --- | --- | --- | --- |
| Ankara | 1430 | pm10, pm2_5, nitrogen_dioxide, ozone, sulphur_dioxide, carbon_monoxide | 12 | 1.467 | 25 | 1.7% |
| Antalya | 1374 | pm10, pm2_5, ozone, sulphur_dioxide, carbon_monoxide | 10 | 1.892 | 8 | 0.6% |
| Bursa | 1414 | pm10, pm2_5, nitrogen_dioxide, ozone, sulphur_dioxide, carbon_monoxide | 12 | 2.093 | 5 | 0.4% |
| Eskişehir | 1379 | pm10, pm2_5, nitrogen_dioxide, ozone, sulphur_dioxide, carbon_monoxide | 12 | 1.798 | 31 | 2.2% |
| İstanbul | 1430 | pm10, pm2_5, nitrogen_dioxide, ozone, sulphur_dioxide, carbon_monoxide | 12 | 1.672 | 29 | 2.0% |
| İzmir | 1001 | pm10, pm2_5, nitrogen_dioxide, ozone, sulphur_dioxide, carbon_monoxide | 12 | 2.065 | 13 | 1.3% |

## Days flagged by each method

Isolation Forest and LOF use DBSCAN's anomaly rate as their contamination, so those three flag about the same number of days; IQR and z-score use their usual thresholds (1.5 × IQR, |z| > 3) on any pollutant.

| city | dbscan | iqr | zscore | isolation_forest | lof |
| --- | --- | --- | --- | --- | --- |
| Ankara | 25 | 120 | 53 | 25 | 25 |
| Antalya | 8 | 156 | 60 | 8 | 8 |
| Bursa | 5 | 153 | 66 | 5 | 5 |
| Eskişehir | 31 | 163 | 73 | 31 | 31 |
| İstanbul | 29 | 132 | 58 | 29 | 29 |
| İzmir | 13 | 96 | 46 | 13 | 13 |

## Overlap between methods

Jaccard index (shared days / days flagged by either), averaged over the cities.

| method | dbscan | iqr | zscore | isolation_forest | lof |
| --- | --- | --- | --- | --- | --- |
| dbscan | 1.00 | 0.14 | 0.31 | 0.54 | 0.29 |
| iqr | 0.14 | 1.00 | 0.44 | 0.14 | 0.07 |
| zscore | 0.31 | 0.44 | 1.00 | 0.31 | 0.11 |
| isolation_forest | 0.54 | 0.14 | 0.31 | 1.00 | 0.09 |
| lof | 0.29 | 0.07 | 0.11 | 0.09 | 1.00 |

## What explains the DBSCAN days

Same-day context from the modelled tables: dust at or above the city's 90th percentile, wind and boundary layer at or below the 25th percentile (stagnant air), or a heating-season month. A day can have several causes.

| cause | days |
| --- | --- |
| stagnant air, heating season | 52 |
| heating season | 28 |
| unexplained | 15 |
| dust transport | 8 |
| dust transport, stagnant air, heating season | 3 |
| dust transport, stagnant air | 3 |
| stagnant air | 2 |

## Modelled (CAMS) against measured

Daily values where both exist. Bias is CAMS minus station.

| city | pollutant | days | station_mean | cams_mean | bias | pearson_r |
| --- | --- | --- | --- | --- | --- | --- |
| Ankara | pm10 | 1430 | 38.15 | 26.73 | -11.42 | 0.67 |
| Ankara | pm2_5 | 1430 | 13.33 | 19.41 | 6.09 | 0.76 |
| Ankara | nitrogen_dioxide | 1430 | 60.67 | 22.61 | -38.05 | 0.80 |
| Antalya | pm10 | 1430 | 40.24 | 15.22 | -25.02 | 0.53 |
| Antalya | pm2_5 | 1403 | 20.28 | 10.02 | -10.26 | 0.52 |
| Antalya | nitrogen_dioxide | 699 | 52.63 | 4.92 | -47.71 | 0.58 |
| Bursa | pm10 | 1430 | 50.43 | 21.10 | -29.33 | 0.57 |
| Bursa | pm2_5 | 1421 | 23.24 | 15.48 | -7.76 | 0.50 |
| Bursa | nitrogen_dioxide | 1430 | 29.66 | 9.74 | -19.92 | 0.32 |
| Eskişehir | pm10 | 1430 | 37.59 | 17.06 | -20.53 | 0.66 |
| Eskişehir | pm2_5 | 1430 | 12.17 | 12.33 | 0.16 | 0.59 |
| Eskişehir | nitrogen_dioxide | 1428 | 40.96 | 9.01 | -31.95 | 0.71 |
| İstanbul | pm10 | 1430 | 37.49 | 29.94 | -7.54 | 0.69 |
| İstanbul | pm2_5 | 1430 | 17.67 | 21.60 | 3.93 | 0.72 |
| İstanbul | nitrogen_dioxide | 1430 | 39.25 | 25.69 | -13.56 | 0.89 |
| İzmir | pm10 | 1427 | 41.22 | 25.82 | -15.41 | 0.69 |
| İzmir | pm2_5 | 1001 | 27.70 | 18.07 | -9.63 | 0.66 |
| İzmir | nitrogen_dioxide | 1428 | 33.36 | 27.69 | -5.67 | 0.77 |

## Limitations

- No ground truth: a flagged day is a day worth a look, not a confirmed event.
- Stations change over time; the city mean on a day depends on which ones report.
- Causes are rules on daily means, not attribution.

## The other 75 provinces (CAMS)

75 provinces have no station series in this project, so the same methods run on their daily CAMS values, with the same rules for eps, contamination and features. CAMS is a smooth model field: it misses local events that only a roadside station sees, and the flagged days are mostly regional episodes (dust, wildfire smoke, winter inversions). Share of days flagged by each method across these provinces, in percent:

| statistic | dbscan | iqr | zscore | isolation_forest | lof |
| --- | --- | --- | --- | --- | --- |
| min | 0.10 | 5.40 | 2.40 | 0.10 | 0.10 |
| median | 0.80 | 10.00 | 4.50 | 0.80 | 0.80 |
| max | 2.70 | 16.00 | 6.40 | 2.70 | 2.70 |
