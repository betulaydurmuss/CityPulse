# Hand-built tables

Small tables that no source publishes in a machine-readable form. Each file
records where every value came from and when it was read.

## tomtom_2025.csv

TomTom Traffic Index 2025, "City" view (central city area, not the metro
area), copied from each city's page on the date in `retrieved`.

| Column | Meaning |
| --- | --- |
| `congestion_pct` | Average congestion level: extra travel time over free flow, in percent |
| `travel_time_10km_s` | Average travel time for a 10 km drive, in seconds |
| `rush_hour_speed_kmh` | Average speed during rush hour |
| `distance_15min_km` | Average distance driven in 15 minutes |

TomTom covers 11 Turkish cities. Eskişehir is not among them, so its transport
dimension relies on OpenStreetMap stop density alone and the report says so.

## tuik/ — Provincial Life Index (D8)

TÜİK's data portal serves the Life Index tables only through its own page, so
they are downloaded by hand from the 2015 press release
(<https://veriportali.tuik.gov.tr/tr/press-release/24561>) and saved here
unchanged:

- `tuik/illerde_yasam_endeksi_gostergeler_2015.xls` — the 41 indicator values
- `tuik/illerde_yasam_endeksi_siralama_2015.xls` — dimension indices and ranks

## stations/ — Measured air quality (D2)

Exported from the Ministry's station download page
(<https://sim.csb.gov.tr/STN/STN_Report/StationDataDownloadNew>): every
station in the six pilot cities, parameters PM10, PM2.5, NO2, O3, SO2 and CO,
hourly, 2023-01-01 to 2026-11-30. One file per city, named by plate code, for
example `stations/26_eskisehir.xlsx`. These exports are large and stay out of
git, like everything under `data/raw/`.
