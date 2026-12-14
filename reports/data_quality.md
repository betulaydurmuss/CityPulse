# Data quality report

Generated 2026-12-14 11:43 UTC by `python -m pipeline.quality_report`. Study period 2023-01-01 to 2026-11-30.

## Rows per source

| Source | Rows |
| --- | --- |
| D1 Air quality, pilot cities (hourly) | 205,920 |
| D1 Air quality, 81 capitals 2025 (hourly) | 709,560 |
| D3 Weather, pilot cities (hourly) | 205,920 |
| D4 İBB traffic, 25 months (cell-hours) | 40,087,669 |
| D6 OpenStreetMap POIs | 235,922 |
| D6 OpenStreetMap green areas | 33,656 |
| D7 Population (province-years) | 2,478 |
| Boundaries: provinces / districts | 81 / 973 |

## Cleaning the hourly series

### Air quality (D1)

205,920 hourly rows in; 0 duplicates dropped; 0 impossible negative values set to missing; 67 hours with PM2.5 above PM10 set to missing.

| Variable | Missing before | Filled (gaps ≤ 3 h) | Missing after | Missing after, share |
| --- | --- | --- | --- | --- |
| pm10 | 67 | 63 | 4 | 0.00% |
| pm2_5 | 67 | 63 | 4 | 0.00% |
| nitrogen_dioxide | 0 | 0 | 0 | 0.00% |
| ozone | 0 | 0 | 0 | 0.00% |
| sulphur_dioxide | 0 | 0 | 0 | 0.00% |
| carbon_monoxide | 0 | 0 | 0 | 0.00% |
| dust | 0 | 0 | 0 | 0.00% |
| european_aqi | 0 | 0 | 0 | 0.00% |
| us_aqi | 0 | 0 | 0 | 0.00% |

### Weather (D3)

205,920 hourly rows in; 0 duplicates dropped; 0 impossible negative values set to missing.

| Variable | Missing before | Filled (gaps ≤ 3 h) | Missing after | Missing after, share |
| --- | --- | --- | --- | --- |
| temperature_2m | 0 | 0 | 0 | 0.00% |
| relative_humidity_2m | 0 | 0 | 0 | 0.00% |
| precipitation | 0 | 0 | 0 | 0.00% |
| wind_speed_10m | 0 | 0 | 0 | 0.00% |
| wind_direction_10m | 0 | 0 | 0 | 0.00% |
| surface_pressure | 0 | 0 | 0 | 0.00% |
| boundary_layer_height | 26208 | 0 | 26208 | 12.73% |

### Outliers flagged, not removed

Computed per city over the whole period. These hours stay in the data; the anomaly module decides what they mean.

| Pollutant | IQR (1.5 × IQR) | z-score (\|z\| > 3) |
| --- | --- | --- |
| pm10 | 11,329 (5.50%) | 3,995 |
| pm2_5 | 10,413 (5.06%) | 3,716 |
| nitrogen_dioxide | 6,681 (3.24%) | 2,700 |
| ozone | 601 (0.29%) | 162 |
| sulphur_dioxide | 13,797 (6.70%) | 4,254 |
| carbon_monoxide | 12,905 (6.27%) | 4,187 |

## Daily table

8,580 city-days. A daily value needs 18 of 24 hours; days are local (Europe/Istanbul).

Missing days per city:

| City | blh_mean | blh_min |
| --- | --- | --- |
| Ankara | 182 | 182 |
| Antalya | 182 | 182 |
| Bursa | 182 | 182 |
| Eskişehir | 182 | 182 |
| İstanbul | 182 | 182 |
| İzmir | 182 | 182 |

## Province table (81 rows)

27 numeric indicators. Missing values are filled with the median of the province's NUTS-1 region.

No indicator needed filling.

## Known issues

- **Boundary layer height has no values for 2024-01-01 to 2024-06-30** in any ERA5 model Open-Meteo serves. The gap is far longer than the 3-hour limit, so it is left missing here; the forecasting step fills it from training data only and says so in its model card.
- **OpenStreetMap coverage is uneven.** Mapped bus stops per km² range from near zero to 2.8 (İstanbul); some of that gap is mapping effort, not transit. Transit indicators are read with that in mind.
- **Air quality D1 is modelled** (CAMS, about 11 km). Measured station data (D2) is checked against it in the anomaly sprint.
- **İBB traffic ends in January 2025**, the last month İBB has published.
