# Data quality report

Generated 2026-12-15 01:08 UTC by `python -m pipeline.quality_report`. Study period 2023-01-01 to 2026-11-30.

## Rows per source

| Source | Rows |
| --- | --- |
| D1 Air quality, 81 provincial capitals (hourly) | 2,779,920 |
| D1 Air quality, 81 capitals 2025 (hourly) | 709,560 |
| D3 Weather, 81 provincial capitals (hourly) | 2,779,920 |
| D4 İBB traffic, 25 months (cell-hours) | 40,087,669 |
| D6 OpenStreetMap POIs | 235,922 |
| D6 OpenStreetMap green areas | 33,656 |
| D7 Population (province-years) | 2,478 |
| Boundaries: provinces / districts | 81 / 973 |

## Cleaning the hourly series

### Air quality (D1)

2,779,920 hourly rows in; 0 duplicates dropped; 0 impossible negative values set to missing; 405 hours with PM2.5 above PM10 set to missing.

| Variable | Missing before | Filled (gaps ≤ 3 h) | Missing after | Missing after, share |
| --- | --- | --- | --- | --- |
| pm10 | 405 | 356 | 49 | 0.00% |
| pm2_5 | 405 | 356 | 49 | 0.00% |
| nitrogen_dioxide | 0 | 0 | 0 | 0.00% |
| ozone | 0 | 0 | 0 | 0.00% |
| sulphur_dioxide | 0 | 0 | 0 | 0.00% |
| carbon_monoxide | 0 | 0 | 0 | 0.00% |
| dust | 0 | 0 | 0 | 0.00% |
| european_aqi | 0 | 0 | 0 | 0.00% |
| us_aqi | 0 | 0 | 0 | 0.00% |

### Weather (D3)

2,779,920 hourly rows in; 0 duplicates dropped; 0 impossible negative values set to missing.

| Variable | Missing before | Filled (gaps ≤ 3 h) | Missing after | Missing after, share |
| --- | --- | --- | --- | --- |
| temperature_2m | 0 | 0 | 0 | 0.00% |
| relative_humidity_2m | 0 | 0 | 0 | 0.00% |
| precipitation | 0 | 0 | 0 | 0.00% |
| wind_speed_10m | 0 | 0 | 0 | 0.00% |
| wind_direction_10m | 0 | 0 | 0 | 0.00% |
| surface_pressure | 0 | 0 | 0 | 0.00% |
| boundary_layer_height | 353808 | 0 | 353808 | 12.73% |

### Outliers flagged, not removed

Computed per city over the whole period. These hours stay in the data; the anomaly module decides what they mean.

| Pollutant | IQR (1.5 × IQR) | z-score (\|z\| > 3) |
| --- | --- | --- |
| pm10 | 136,681 (4.92%) | 49,939 |
| pm2_5 | 96,276 (3.46%) | 39,192 |
| nitrogen_dioxide | 106,158 (3.82%) | 44,752 |
| ozone | 7,057 (0.25%) | 3,601 |
| sulphur_dioxide | 152,663 (5.49%) | 51,307 |
| carbon_monoxide | 100,135 (3.60%) | 39,787 |

## Daily table

115,830 city-days. A daily value needs 18 of 24 hours; days are local (Europe/Istanbul).

Missing days per city:

| City | pm10 | pm2_5 | pm10_max | pm2_5_max | blh_mean | blh_min |
| --- | --- | --- | --- | --- | --- | --- |
| Adana | 0 | 0 | 0 | 0 | 182 | 182 |
| Adıyaman | 0 | 0 | 0 | 0 | 182 | 182 |
| Afyonkarahisar | 0 | 0 | 0 | 0 | 182 | 182 |
| Ağrı | 0 | 0 | 0 | 0 | 182 | 182 |
| Amasya | 0 | 0 | 0 | 0 | 182 | 182 |
| Ankara | 0 | 0 | 0 | 0 | 182 | 182 |
| Antalya | 0 | 0 | 0 | 0 | 182 | 182 |
| Artvin | 0 | 0 | 0 | 0 | 182 | 182 |
| Aydın | 0 | 0 | 0 | 0 | 182 | 182 |
| Balıkesir | 0 | 0 | 0 | 0 | 182 | 182 |
| Bilecik | 0 | 0 | 0 | 0 | 182 | 182 |
| Bingöl | 0 | 0 | 0 | 0 | 182 | 182 |
| Bitlis | 0 | 0 | 0 | 0 | 182 | 182 |
| Bolu | 0 | 0 | 0 | 0 | 182 | 182 |
| Burdur | 0 | 0 | 0 | 0 | 182 | 182 |
| Bursa | 0 | 0 | 0 | 0 | 182 | 182 |
| Çanakkale | 0 | 0 | 0 | 0 | 182 | 182 |
| Çankırı | 0 | 0 | 0 | 0 | 182 | 182 |
| Çorum | 0 | 0 | 0 | 0 | 182 | 182 |
| Denizli | 0 | 0 | 0 | 0 | 182 | 182 |
| Diyarbakır | 0 | 0 | 0 | 0 | 182 | 182 |
| Edirne | 0 | 0 | 0 | 0 | 182 | 182 |
| Elazığ | 0 | 0 | 0 | 0 | 182 | 182 |
| Erzincan | 0 | 0 | 0 | 0 | 182 | 182 |
| Erzurum | 0 | 0 | 0 | 0 | 182 | 182 |
| Eskişehir | 0 | 0 | 0 | 0 | 182 | 182 |
| Gaziantep | 0 | 0 | 0 | 0 | 182 | 182 |
| Giresun | 0 | 0 | 0 | 0 | 182 | 182 |
| Gümüşhane | 0 | 0 | 0 | 0 | 182 | 182 |
| Hakkari | 0 | 0 | 0 | 0 | 182 | 182 |
| Hatay | 0 | 0 | 0 | 0 | 182 | 182 |
| Isparta | 0 | 0 | 0 | 0 | 182 | 182 |
| Mersin | 0 | 0 | 0 | 0 | 182 | 182 |
| İstanbul | 0 | 0 | 0 | 0 | 182 | 182 |
| İzmir | 0 | 0 | 0 | 0 | 182 | 182 |
| Kars | 0 | 0 | 0 | 0 | 182 | 182 |
| Kastamonu | 0 | 0 | 0 | 0 | 182 | 182 |
| Kayseri | 0 | 0 | 0 | 0 | 182 | 182 |
| Kırklareli | 0 | 0 | 0 | 0 | 182 | 182 |
| Kırşehir | 0 | 0 | 0 | 0 | 182 | 182 |
| Kocaeli | 1 | 1 | 1 | 1 | 182 | 182 |
| Konya | 0 | 0 | 0 | 0 | 182 | 182 |
| Kütahya | 0 | 0 | 0 | 0 | 182 | 182 |
| Malatya | 0 | 0 | 0 | 0 | 182 | 182 |
| Manisa | 0 | 0 | 0 | 0 | 182 | 182 |
| Kahramanmaraş | 0 | 0 | 0 | 0 | 182 | 182 |
| Mardin | 0 | 0 | 0 | 0 | 182 | 182 |
| Muğla | 0 | 0 | 0 | 0 | 182 | 182 |
| Muş | 0 | 0 | 0 | 0 | 182 | 182 |
| Nevşehir | 0 | 0 | 0 | 0 | 182 | 182 |
| Niğde | 0 | 0 | 0 | 0 | 182 | 182 |
| Ordu | 0 | 0 | 0 | 0 | 182 | 182 |
| Rize | 0 | 0 | 0 | 0 | 182 | 182 |
| Sakarya | 0 | 0 | 0 | 0 | 182 | 182 |
| Samsun | 0 | 0 | 0 | 0 | 182 | 182 |
| Siirt | 0 | 0 | 0 | 0 | 182 | 182 |
| Sinop | 0 | 0 | 0 | 0 | 182 | 182 |
| Sivas | 0 | 0 | 0 | 0 | 182 | 182 |
| Tekirdağ | 0 | 0 | 0 | 0 | 182 | 182 |
| Tokat | 0 | 0 | 0 | 0 | 182 | 182 |
| Trabzon | 0 | 0 | 0 | 0 | 182 | 182 |
| Tunceli | 0 | 0 | 0 | 0 | 182 | 182 |
| Şanlıurfa | 0 | 0 | 0 | 0 | 182 | 182 |
| Uşak | 0 | 0 | 0 | 0 | 182 | 182 |
| Van | 0 | 0 | 0 | 0 | 182 | 182 |
| Yozgat | 0 | 0 | 0 | 0 | 182 | 182 |
| Zonguldak | 0 | 0 | 0 | 0 | 182 | 182 |
| Aksaray | 0 | 0 | 0 | 0 | 182 | 182 |
| Bayburt | 0 | 0 | 0 | 0 | 182 | 182 |
| Karaman | 0 | 0 | 0 | 0 | 182 | 182 |
| Kırıkkale | 0 | 0 | 0 | 0 | 182 | 182 |
| Batman | 0 | 0 | 0 | 0 | 182 | 182 |
| Şırnak | 0 | 0 | 0 | 0 | 182 | 182 |
| Bartın | 0 | 0 | 0 | 0 | 182 | 182 |
| Ardahan | 0 | 0 | 0 | 0 | 182 | 182 |
| Iğdır | 0 | 0 | 0 | 0 | 182 | 182 |
| Yalova | 0 | 0 | 0 | 0 | 182 | 182 |
| Karabük | 0 | 0 | 0 | 0 | 182 | 182 |
| Kilis | 0 | 0 | 0 | 0 | 182 | 182 |
| Osmaniye | 0 | 0 | 0 | 0 | 182 | 182 |
| Düzce | 0 | 0 | 0 | 0 | 182 | 182 |

## Station readings (D2)

85 fixed stations within 30 km of the six capitals, 85 with readings; 2,881,784 station-hours. 245 duplicates dropped, 2199 negative values and 69,119 hours with PM2.5 above PM10 set to missing.

A reading unchanged for more than six hours counts as a stuck sensor. A station missing more than 25% of a year's hours for a pollutant is left out of that year's city value; the last columns show stations kept / stations measuring.

| Pollutant | Stuck hours removed | Filled (gaps ≤ 3 h) | 2023 | 2024 | 2025 | 2026 |
| --- | --- | --- | --- | --- | --- | --- |
| pm10 | 2977 | 58045 | 69 / 76 | 66 / 76 | 65 / 76 | 70 / 76 |
| pm2_5 | 2464 | 50232 | 38 / 43 | 39 / 43 | 37 / 43 | 39 / 43 |
| nitrogen_dioxide | 676 | 16959 | 53 / 65 | 50 / 67 | 56 / 69 | 63 / 69 |
| ozone | 394 | 10771 | 37 / 41 | 36 / 44 | 35 / 43 | 41 / 43 |
| sulphur_dioxide | 1786 | 10829 | 57 / 63 | 48 / 63 | 50 / 63 | 56 / 64 |
| carbon_monoxide | 412 | 8570 | 33 / 45 | 38 / 48 | 40 / 50 | 46 / 51 |

## Province table (81 rows)

27 numeric indicators. Missing values are filled with the median of the province's NUTS-1 region.

No indicator needed filling.

## Known issues

- **Boundary layer height has no values for 2024-01-01 to 2024-06-30** in any ERA5 model Open-Meteo serves. The gap is far longer than the 3-hour limit, so it is left missing here; the forecasting step fills it from training data only and says so in its model card.
- **OpenStreetMap coverage is uneven.** Mapped bus stops per km² range from near zero to 2.8 (İstanbul); some of that gap is mapping effort, not transit. Transit indicators are read with that in mind.
- **Air quality D1 is modelled** (CAMS, about 11 km). The comparison with the stations is in `reports/model_vs_station.csv` and the anomaly model card.
- **İBB traffic ends in January 2025**, the last month İBB has published.
