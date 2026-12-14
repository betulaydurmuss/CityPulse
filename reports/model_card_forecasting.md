# Model card: air quality forecast

Trained 2026-12-14 with `python -m ml.forecasting`.

## Task

Forecast the daily mean PM2.5 and European AQI of each pilot city one to seven days ahead. One model per target and horizon (direct multi-step).

- **PM2.5 (µg/m³): the Random Forest beats persistence at one day** (MAE 2.47 against 3.06, 19% lower error).
- **European AQI: the Random Forest beats persistence at one day** (MAE 3.08 against 4.21, 27% lower error).

## Data and split

Daily CAMS air quality and ERA5 weather from `data/processed/features_daily.parquet`. Features known at the end of the origin day (the target today, lags of 1, 2, 3 and 7 days for six pollutants, 3- and 7-day means), the weather and calendar of the target day, and the city one-hot. Training uses reanalysis weather for the target day; in production it comes from the Open-Meteo forecast, which is less accurate, so live errors will be somewhat larger than the test errors below.

Test period: target dates from 2026-06-01 on, never used for fitting or tuning. Inside training, every statistic is learned from training rows only: the boundary layer gap (2024-01 to 2024-06) is filled with the training median for the same city and month and flagged, other gaps with training medians, and the target is clipped to its training 1st and 99th percentiles before fitting.

## Models

- Baselines: persistence (target day = origin day) and seasonal naive (same weekday one week before the target day).
- Linear Regression and Ridge (alpha tuned per horizon), both on standardised features.
- Random Forest, random_state = 42, tuned with RandomizedSearchCV (20 settings) over a 5-fold TimeSeriesSplit at one day and reused for longer horizons.
- Uncertainty band: the 10th to 90th percentile of the forest's errors on the last time-series fold of the training period.

Band accuracy counts days whose forecast falls in the same band as the actual value (European AQI bands 20/40/60/80/100; EEA PM2.5 bands 10/20/25/50/75 µg/m³).

## PM2.5 (µg/m³)

7,440 training rows and 1,098 test rows at one day. Forest settings: `{'n_estimators': 300, 'min_samples_leaf': 2, 'max_features': 1.0, 'max_depth': 16}`.

One day ahead, test period:

| method | mae | rmse | r2 | band accuracy |
| --- | --- | --- | --- | --- |
| persistence | 3.06 | 4.72 | 0.44 | 0.68 |
| seasonal_naive | 5.10 | 7.37 | -0.37 | 0.52 |
| linear | 2.82 | 3.76 | 0.64 | 0.72 |
| ridge | 2.81 | 3.75 | 0.65 | 0.72 |
| random_forest | 2.47 | 3.43 | 0.70 | 0.73 |

MAE by horizon (days):

| horizon | persistence | seasonal_naive | linear | ridge | random_forest |
| --- | --- | --- | --- | --- | --- |
| 1 | 3.06 | 5.10 | 2.82 | 2.81 | 2.47 |
| 2 | 4.50 | 5.10 | 3.56 | 3.53 | 3.10 |
| 3 | 4.97 | 5.10 | 3.73 | 3.70 | 3.26 |
| 4 | 5.20 | 5.10 | 3.84 | 3.79 | 3.34 |
| 5 | 5.16 | 5.10 | 3.88 | 3.84 | 3.39 |
| 6 | 5.06 | 5.10 | 3.91 | 3.87 | 3.44 |
| 7 | 5.10 | 5.10 | 3.91 | 3.86 | 3.41 |

MAE one day ahead, per city:

| city | persistence | ridge | random_forest |
| --- | --- | --- | --- |
| Ankara | 3.20 | 3.36 | 2.91 |
| Antalya | 1.49 | 1.69 | 1.44 |
| Bursa | 3.36 | 2.60 | 2.57 |
| Eskişehir | 2.60 | 2.08 | 2.08 |
| İstanbul | 4.42 | 4.48 | 3.21 |
| İzmir | 3.29 | 2.63 | 2.60 |

Permutation importance one day ahead (increase in MAE when the column is shuffled): pm2_5 2.20, wind_speed_mean_target_day 0.45, blh_mean_target_day 0.18, city_7 0.15, nitrogen_dioxide_lag7 0.11, ozone_lag1 0.10, city_34 0.10, pressure_mean_target_day 0.09

## European AQI

7,440 training rows and 1,098 test rows at one day. Forest settings: `{'n_estimators': 300, 'min_samples_leaf': 2, 'max_features': 1.0, 'max_depth': 16}`.

One day ahead, test period:

| method | mae | rmse | r2 | band accuracy |
| --- | --- | --- | --- | --- |
| persistence | 4.21 | 5.69 | 0.45 | 0.80 |
| seasonal_naive | 7.21 | 9.19 | -0.42 | 0.67 |
| linear | 3.21 | 4.08 | 0.72 | 0.85 |
| ridge | 3.21 | 4.08 | 0.72 | 0.85 |
| random_forest | 3.08 | 3.93 | 0.74 | 0.87 |

MAE by horizon (days):

| horizon | persistence | seasonal_naive | linear | ridge | random_forest |
| --- | --- | --- | --- | --- | --- |
| 1 | 4.21 | 7.21 | 3.21 | 3.21 | 3.08 |
| 2 | 6.22 | 7.21 | 4.08 | 4.08 | 3.74 |
| 3 | 7.01 | 7.21 | 4.22 | 4.22 | 3.71 |
| 4 | 7.27 | 7.21 | 4.28 | 4.27 | 3.71 |
| 5 | 7.17 | 7.21 | 4.30 | 4.30 | 3.77 |
| 6 | 7.04 | 7.21 | 4.34 | 4.34 | 3.78 |
| 7 | 7.21 | 7.21 | 4.35 | 4.35 | 3.85 |

MAE one day ahead, per city:

| city | persistence | ridge | random_forest |
| --- | --- | --- | --- |
| Ankara | 4.45 | 3.70 | 3.75 |
| Antalya | 2.24 | 2.40 | 2.29 |
| Bursa | 4.40 | 3.36 | 3.11 |
| Eskişehir | 4.04 | 3.08 | 3.20 |
| İstanbul | 5.12 | 3.85 | 3.57 |
| İzmir | 4.98 | 2.88 | 2.54 |

Permutation importance one day ahead (increase in MAE when the column is shuffled): european_aqi 2.94, wind_speed_mean_target_day 0.99, nitrogen_dioxide_lag7 0.21, city_34 0.20, wind_v_target_day 0.19, city_7 0.18, precipitation_sum_target_day 0.13, blh_mean_target_day 0.08

## Limitations

- The target is CAMS, a model. It tracks the stations' day-to-day changes but misses part of their level (see the anomaly model card); these forecasts describe the CAMS series.
- Error grows little with the horizon because training and testing both use the observed weather of the target day. With forecast weather, which loses skill after a few days, live errors at five to seven days will be noticeably larger.
- Six months of test data cover one summer and one autumn, not a full winter.
