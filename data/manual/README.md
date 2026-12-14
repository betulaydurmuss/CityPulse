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
