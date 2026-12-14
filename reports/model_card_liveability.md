# Model card: liveability profile score

## What it is

A transparent composite index, not a learned model. Each province gets five
dimension scores and one overall score, all on a 0–100 scale where higher is
always better. The smart city report and the ranking on the compare page use it.

Code: `api/liveability.py`. Report text: `api/reports/`.

## Dimensions and indicators

| Dimension | Indicators | Direction | Scaled across |
|---|---|---|---|
| Amenities | hospitals, universities, schools per 100,000 people (OSM 2026); TÜİK Provincial Life Index 2015 health and education sub-indices (see limitations) | higher is better | 81 provinces |
| Transport | TomTom average congestion and 10 km travel time (2025) | lower is better | 6 pilots |
|  | public transport stops per km² (OSM 2026) | higher is better | 81 provinces |
| Environment | annual mean PM2.5 (CAMS 2025) | lower is better | 81 provinces |
|  | share of good AQI days (CAMS 2025), green space per person (OSM 2026) | higher is better | 81 provinces |
| Social life | museums, theatres, restaurants, cafés, parks per 100,000 people (OSM 2026) | higher is better | 81 provinces |
| Near-term trend | 7-day PM2.5 forecast mean against the last 30 days; DBSCAN unusual days in the last 90 days | lower is better | 6 pilots |

## Method

1. Across the 81 provinces each indicator is clipped to its 5th and 95th
   percentiles. Without this, Istanbul's stop density (2.8 per km², the national
   mean is 0.08) or a small province's museums per person would squash every
   other province into a narrow band near zero.
2. Each indicator is min-max scaled to 0–100 and flipped where lower is better.
   Pilot-only indicators are scaled among the six pilots without clipping.
3. A dimension score is the mean of its available indicators.
4. The overall score is the weighted mean of the available dimensions. The
   default weights are equal; the compare page lets the reader change them.
5. Strengths and weaknesses in the report are the two indicators where the city
   ranks best and worst among its peers. They use rank, not the scaled score,
   so they do not depend on how skewed an indicator is.

## Results (14 December 2026, equal weights)

| Rank of 81 | Province | Overall | Amenities | Transport | Environment | Social | Trend |
|---|---|---|---|---|---|---|---|
| 1 | Nevşehir | 66 | 65 | 7 | 93 | 97 | – |
| 2 | Antalya | 65 | 22 | 48 | 66 | 87 | 100 |
| 12 | İzmir | 47 | 27 | 63 | 9 | 65 | 71 |
| 23 | Ankara | 41 | 39 | 72 | 24 | 55 | 17 |
| 26 | İstanbul | 39 | 32 | 46 | 8 | 61 | 50 |
| 32 | Bursa | 36 | 11 | 75 | 21 | 29 | 43 |
| 34 | Eskişehir | 35 | 30 | 7 | 53 | 59 | 27 |

## Limitations

- **Per-capita counts favour small, touristic provinces.** Nevşehir
  (Cappadocia) tops the social dimension because it has many museums and
  restaurants for a small population. The score describes facilities per
  resident, not the size of a city's offer.
- **Pilots and other provinces are not scored on the same dimensions.** Pilots
  carry a trend dimension and traffic indicators that others lack, so the
  overall rank across the 81 provinces mixes different sets of indicators. The
  report says which scope each rank uses.
- **OSM completeness varies by province.** A low amenity count can mean that
  mapping is incomplete rather than that facilities are missing.
- **The trend dimension changes daily**, because it follows the live forecast
  and the anomaly scan. The worker stores each day's report in `city_reports`.
- **The Provincial Life Index is from 2015.** TÜİK has not published it
  since. The loader reads `data/manual/tuik/life_index_2015.csv` (the 11
  dimension indices for 81 provinces, transcribed from the appendix of Özbek
  (2019), which reprints the TÜİK table, and checked against the overall index
  that TÜİK announced). The score uses the health and education
  sub-indices; the report states the year. Adding them raises the amenity
  scores of provinces that OpenStreetMap undercounts (Bursa 11 → 37) and moves
  the overall ranking little (ρ = 0.98).
- **Equal weights are a choice, not a finding.**
