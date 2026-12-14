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

## tuik/life_index_2015.csv — Provincial Life Index (D8)

TÜİK İllerde Yaşam Endeksi 2015 (press release 24561,
<https://veriportali.tuik.gov.tr/tr/press-release/24561>): the index of each of
the 11 dimensions, 0 to 1, for the 81 provinces. TÜİK has not repeated the
survey, and its data portal refuses automated downloads, so the values are
transcribed from Appendix 1 (Ek 1) of a paper that reprints the TÜİK table:

> Özbek, A. (2019). Türkiye'deki İllerin EDAS ve WASPAS Yöntemleri ile
> Yaşanabilirlik Kriterlerine Göre Sıralanması, Cilt 9, Sayı 1, Ek 1.
> <https://dergipark.org.tr/en/download/article-file/656946>

Checks against figures that TÜİK announced: the mean of the 11 dimensions gives
the overall index (Isparta 0.6745, Sakarya 0.6737, Bolu 0.6553, Muş 0.2765,
Ağrı 0.2975), Isparta has the highest health index (0.8408), Tunceli the
highest education index, and Şırnak's education index is 0.1634. Province
names in the PDF lost their Turkish letters; each row was matched to its plate
and all 81 plates appear once.

| Column | TÜİK dimension |
| --- | --- |
| `housing` | Konut |
| `work_life` | Çalışma hayatı |
| `income_wealth` | Gelir ve servet |
| `health` | Sağlık |
| `education` | Eğitim |
| `environment` | Çevre |
| `safety` | Güvenlik |
| `civic_engagement` | Sivil katılım |
| `infrastructure_access` | Altyapı hizmetlerine erişim |
| `social_life` | Sosyal yaşam |
| `life_satisfaction` | Yaşam memnuniyeti |

`python -m api.load` writes them to `city_indicators` as `life_index_<column>`
(source "TÜİK İllerde Yaşam Endeksi", year 2015). The liveability score uses
`life_index_health` and `life_index_education`.
