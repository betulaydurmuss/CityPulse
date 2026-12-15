# Model card: air quality forecast

Trained 2026-12-15 with `python -m ml.forecasting`.

## Task

Forecast the daily mean PM2.5 and European AQI of each of the 81 provincial capitals one to seven days ahead. One model per target and horizon (direct multi-step), pooled over the provinces with a dummy per province.

- **PM2.5 (µg/m³): the Random Forest beats persistence at one day** (MAE 1.84 against 2.16, 15% lower error).
- **European AQI: the Random Forest beats persistence at one day** (MAE 2.65 against 3.09, 14% lower error).

## Data and split

Daily CAMS air quality and ERA5 weather from `data/processed/features_daily.parquet`. Features known at the end of the origin day (the target today, lags of 1, 2, 3 and 7 days for six pollutants, 3- and 7-day means), the weather and calendar of the target day, and the city one-hot. Training uses reanalysis weather for the target day; in production it comes from the Open-Meteo forecast, which is less accurate, so live errors will be somewhat larger than the test errors below.

Test period: target dates from 2026-06-01 on, never used for fitting or tuning. Inside training, every statistic is learned from training rows only: the boundary layer gap (2024-01 to 2024-06) is filled with the training median for the same city and month and flagged, other gaps with training medians, and the target is clipped to its training 1st and 99th percentiles before fitting.

## Models

- Baselines: persistence (target day = origin day) and seasonal naive (same weekday one week before the target day).
- Linear Regression and Ridge (alpha tuned per horizon), both on standardised features.
- Random Forest, random_state = 42, tuned with RandomizedSearchCV (12 settings) over a 5-fold TimeSeriesSplit at one day and reused for longer horizons.
- Uncertainty band: the 10th to 90th percentile of the forest's errors on the last time-series fold of the training period.

Band accuracy counts days whose forecast falls in the same band as the actual value (European AQI bands 20/40/60/80/100; EEA PM2.5 bands 10/20/25/50/75 µg/m³).

## PM2.5 (µg/m³)

100,437 training rows and 14,823 test rows at one day. Forest settings: `{'n_estimators': 100, 'min_samples_leaf': 4, 'max_features': 1.0, 'max_depth': None}`.

One day ahead, test period:

| method | mae | rmse | r2 | band accuracy |
| --- | --- | --- | --- | --- |
| persistence | 2.16 | 3.38 | 0.59 | 0.80 |
| seasonal_naive | 3.84 | 5.53 | -0.10 | 0.66 |
| linear | 2.12 | 2.98 | 0.68 | 0.80 |
| ridge | 2.11 | 2.98 | 0.68 | 0.80 |
| random_forest | 1.84 | 2.78 | 0.72 | 0.82 |

MAE by horizon (days):

| horizon | persistence | seasonal_naive | linear | ridge | random_forest |
| --- | --- | --- | --- | --- | --- |
| 1 | 2.16 | 3.84 | 2.12 | 2.11 | 1.84 |
| 2 | 3.14 | 3.84 | 2.84 | 2.81 | 2.46 |
| 3 | 3.57 | 3.84 | 3.07 | 3.03 | 2.62 |
| 4 | 3.75 | 3.84 | 3.17 | 3.13 | 2.69 |
| 5 | 3.79 | 3.84 | 3.22 | 3.19 | 2.73 |
| 6 | 3.82 | 3.84 | 3.26 | 3.22 | 2.75 |
| 7 | 3.84 | 3.84 | 3.28 | 3.24 | 2.78 |

MAE one day ahead, per pilot city:

| city | persistence | ridge | random_forest |
| --- | --- | --- | --- |
| Ankara | 3.20 | 3.35 | 2.64 |
| Antalya | 1.49 | 1.41 | 1.44 |
| Bursa | 3.36 | 2.72 | 2.56 |
| Eskişehir | 2.60 | 2.01 | 2.08 |
| İstanbul | 4.42 | 4.12 | 3.63 |
| İzmir | 3.29 | 2.94 | 2.49 |

Across all 81 provinces the forest beats persistence one day ahead in 78; its median MAE is 1.66 against 1.86 for persistence.

Permutation importance one day ahead (increase in MAE when the column is shuffled): pm2_5 2.60, precipitation_sum_target_day 0.12, wind_v_target_day 0.11, wind_speed_mean_target_day 0.07, blh_mean_target_day 0.04, pm2_5_lag1 0.03, pm2_5_mean7 0.03, nitrogen_dioxide_lag7 0.02

## European AQI

100,440 training rows and 14,823 test rows at one day. Forest settings: `{'n_estimators': 100, 'min_samples_leaf': 4, 'max_features': 1.0, 'max_depth': None}`.

One day ahead, test period:

| method | mae | rmse | r2 | band accuracy |
| --- | --- | --- | --- | --- |
| persistence | 3.09 | 4.25 | 0.63 | 0.87 |
| seasonal_naive | 5.45 | 7.09 | -0.02 | 0.78 |
| linear | 2.79 | 3.63 | 0.73 | 0.89 |
| ridge | 2.80 | 3.64 | 0.73 | 0.89 |
| random_forest | 2.65 | 3.52 | 0.75 | 0.89 |

MAE by horizon (days):

| horizon | persistence | seasonal_naive | linear | ridge | random_forest |
| --- | --- | --- | --- | --- | --- |
| 1 | 3.09 | 5.45 | 2.79 | 2.80 | 2.65 |
| 2 | 4.44 | 5.45 | 3.68 | 3.67 | 3.42 |
| 3 | 5.07 | 5.45 | 3.96 | 3.95 | 3.63 |
| 4 | 5.34 | 5.45 | 4.07 | 4.06 | 3.70 |
| 5 | 5.39 | 5.45 | 4.12 | 4.11 | 3.73 |
| 6 | 5.42 | 5.45 | 4.16 | 4.15 | 3.77 |
| 7 | 5.45 | 5.45 | 4.18 | 4.17 | 3.78 |

MAE one day ahead, per pilot city:

| city | persistence | ridge | random_forest |
| --- | --- | --- | --- |
| Ankara | 4.45 | 3.94 | 3.60 |
| Antalya | 2.24 | 2.04 | 2.12 |
| Bursa | 4.40 | 3.44 | 3.30 |
| Eskişehir | 4.04 | 3.16 | 3.25 |
| İstanbul | 5.12 | 4.16 | 4.40 |
| İzmir | 4.98 | 3.80 | 3.49 |

Across all 81 provinces the forest beats persistence one day ahead in 80; its median MAE is 2.58 against 2.91 for persistence.

Permutation importance one day ahead (increase in MAE when the column is shuffled): european_aqi 3.62, precipitation_sum_target_day 0.17, wind_v_target_day 0.12, wind_speed_mean_target_day 0.11, nitrogen_dioxide_lag7 0.06, european_aqi_mean7 0.05, pressure_mean_target_day 0.03, blh_mean_target_day 0.02

## Limitations

- The target is CAMS, a model. It tracks the stations' day-to-day changes but misses part of their level (see the anomaly model card); these forecasts describe the CAMS series.
- Error grows little with the horizon because training and testing both use the observed weather of the target day. With forecast weather, which loses skill after a few days, live errors at five to seven days will be noticeably larger.
- Six months of test data cover one summer and one autumn, not a full winter.
