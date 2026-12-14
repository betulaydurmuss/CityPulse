# CityPulse

City discovery, analysis and decision support for Turkish cities.

CityPulse is a Data Mining course project. It starts with six pilot cities —
Istanbul, Ankara, Izmir, Bursa, Antalya and Eskişehir — and places them against
all 81 provinces wherever the data allows it.

## The idea

City guides show places. Smart city dashboards show measurements. Neither tells a
person deciding where to live, study or travel what a city is actually like to
live in, how it differs from the cities around it, or where its environment is
heading. CityPulse puts the two halves together: what a city contains, how its air
and traffic behave, which other provinces it resembles, and what the next few days
are likely to bring — every statement backed by a number and every number by a
named source.

## What it answers

| Question | Module | Data mining method |
| --- | --- | --- |
| What is in this city? | Explore | Data collection and integration, spatial data |
| How does it live and breathe? | Analyse | Exploratory analysis, descriptive statistics |
| Which provinces is it like? | Compare | K-Means, hierarchical clustering, PCA |
| When did something unusual happen? | Detect | DBSCAN against IQR, z-score, Isolation Forest, LOF |
| What will the air be like this week? | Forecast | Linear Regression, Random Forest |
| So what is it like overall? | Report | Liveability score, rule-based interpretation |

## Data sources and licences

Raw data is never committed. Every source has a fetch script under `pipeline/`,
and `make data` (or `uv run python -m pipeline`) runs them in order. Responses
are cached under `data/cache/`, so a second run does not touch the sources.

| # | Data | Source | Script | Coverage | Licence |
| --- | --- | --- | --- | --- | --- |
| D1 | Air quality, modelled | [Open-Meteo Air Quality API](https://open-meteo.com/en/docs/air-quality-api) (CAMS) | `fetch_air_quality` | PM10, PM2.5, NO₂, O₃, SO₂, CO, dust, European and US AQI; hourly 2023-01 to 2026-11 for the pilots, 2025 for all 81 capitals | CC BY 4.0, attribution to CAMS and Open-Meteo |
| D2 | Air quality, measured | [National Air Quality Monitoring Network](https://sim.csb.gov.tr/STN/STN_Report/StationDataDownloadNew) | `fetch_stations` | Hourly readings from 85 fixed stations within 30 km of the six capitals, 2023-01 onwards | Public data, source credited |
| D3 | Weather | [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) (ERA5) | `fetch_weather` | Temperature, humidity, rain, wind, pressure, boundary layer height; hourly | CC BY 4.0 |
| D4 | Traffic, Istanbul | [İBB hourly traffic density](https://data.ibb.gov.tr/en/dataset/hourly-traffic-density-data-set) | `fetch_ibb_traffic` | Speed and vehicle count per geohash cell and hour, 2023-01 to 2025-01 | İBB Open Data Licence |
| D5 | Traffic, city summary | [TomTom Traffic Index 2025](https://www.tomtom.com/traffic-index/) | `data/manual/tomtom_2025.csv` | Congestion, travel time per 10 km, rush-hour speed; 11 Turkish cities | Credited, academic use |
| D6 | Places and green space | OpenStreetMap via the [Geofabrik extract](https://download.geofabrik.de/europe/turkey.html) | `fetch_osm` | 21 POI categories and park polygons for all of Turkey | ODbL, © OpenStreetMap contributors |
| D7 | Population | [TÜİK Population Statistics Portal](https://nip.tuik.gov.tr/) (ADNKS) | `fetch_population` | 81 provinces, every published year up to 2025 | Public data, source credited |
| D8 | Provincial Life Index | [TÜİK](https://veriportali.tuik.gov.tr/) | manual download | 81 provinces, 41 indicators in 11 dimensions, 2015 | Public data, source credited |
| D9 | City introductions | Wikipedia REST API | `fetch_wikipedia` | Lead paragraph in Turkish and English | CC BY-SA 4.0 |
| — | Boundaries | [geoBoundaries](https://www.geoboundaries.org/) gbOpen ADM1 and ADM2, capitals from Wikidata | `fetch_boundaries` | 81 provinces, 973 districts | ODbL; Wikidata CC0 |

Three choices are worth stating:

- **OpenStreetMap is read from a local extract, not Overpass.** The public
  Overpass servers refuse country-sized queries. The Geofabrik extract holds the
  same data, has no rate limit and pins the result to the extract's date.
- **Station data comes from the portal's own endpoints.** The Ministry's download
  page loads its station list and readings as JSON; `fetch_stations` calls the same
  endpoints, one station-year at a time with a pause between requests.
- **Modelled and measured air quality stay separate.** CAMS gives a complete,
  long series, which suits training a forecast, but it is a model. Claims about
  unusual measurements rest on the station network, and the gap between the two
  is reported as its own analysis.
- **Old data is labelled.** The Life Index is from 2015; every screen and report
  shows the year of each indicator next to its value.

## How the models work

Each model has a card in `reports/` with its data, settings, metrics and
limits. All randomness uses `random_state = 42`.

- **Clustering** (`ml/clustering.py`, [card](reports/model_card_clustering.md)).
  18 indicators for all 81 provinces: density, pollutants, clean-air days,
  facilities per person, stop density and green space. Skewed columns are
  log-transformed, near-duplicates (r > 0.9) are dropped, and everything is
  standardised. K-Means is run for k = 2…8 and checked against Ward clustering.
  k = 4 is chosen: it is the elbow, and it has the best combined silhouette and
  Davies–Bouldin rank in the 3–6 range. PCA gives the 2-D view, and Euclidean
  distance in the standardised space gives the five most similar provinces.
- **Unusual days** (`ml/anomaly.py`, [card](reports/model_card_anomaly.md)).
  DBSCAN runs on each city's standardised daily station means, with
  min_samples = 2 × dimensions and eps taken from the knee of the k-distance
  curve. IQR, z-score, Isolation Forest and LOF flag days as well and are
  compared with Jaccard overlap. Each flagged day is explained with same-day
  dust, wind, boundary layer and season.
- **Forecast** (`ml/forecasting.py`, [card](reports/model_card_forecasting.md)).
  Daily PM2.5 and European AQI for one to seven days ahead, with one model per
  horizon. The features are the lags and rolling means of six pollutants, the
  target day's weather and calendar, and the city. Persistence and seasonal
  naive are the baselines; Linear, Ridge and a tuned Random Forest
  (TimeSeriesSplit) are the models. The test period is June 2026 onward and is
  never used for fitting. The band comes from the forest's errors on the last
  training fold.
- **Liveability profile** (`api/liveability.py`, [card](reports/model_card_liveability.md)).
  Five dimensions on 0–100: amenities, transport, environment, social life
  and near-term trend. Each indicator is clipped to its 5th–95th percentile and
  min-max scaled, with its direction flipped when lower is better. The overall
  score is the weighted mean, and the compare page lets readers set the
  weights.
- **Report** (`api/reports/`). Rule-based text from Jinja templates in Turkish
  and English. Every sentence takes its numbers from the database, and no
  language model is involved. The same report is served as JSON for the page
  and as an A4 PDF built with ReportLab.

## Results

**Clustering.** At k = 4, silhouette is 0.158 and Davies–Bouldin 1.551. The
clusters are:

| Cluster | Provinces | Profile |
| --- | --- | --- |
| 1 | 5: Ankara, İstanbul, İzmir, Kocaeli, Yalova | high stop and population density, the most NO₂ and SO₂ |
| 2 | 30, mostly eastern, central and Black Sea | clean air (90% good days), few facilities per person |
| 3 | 23, incl. Antalya and Eskişehir | many museums and restaurants per person |
| 4 | 23, incl. Bursa | fewest clean-air days (58%), high SO₂ |

The two PCA components explain 54% of the variance. PC1 is pollution and
density, and PC2 is education and culture per person.

**Unusual days.** DBSCAN flags 0.4% (Bursa) to 2.2% (Eskişehir) of days.
Isolation Forest agrees most with DBSCAN (Jaccard 0.54), and the univariate IQR
rule agrees least (0.14). Of the 111 DBSCAN days, 96 are explained by stagnant
air, the heating season or dust transport.

**Forecast, one day ahead, test period:**

| Target | Persistence MAE | Ridge MAE | Random Forest MAE | RF R² |
| --- | --- | --- | --- | --- |
| PM2.5 (µg/m³) | 3.06 | 2.81 | **2.47** | 0.70 |
| European AQI | 4.21 | 3.21 | **3.08** | 0.74 |

The forest's PM2.5 error is 19% below persistence at one day. At seven days
the gap widens: 3.41 against 5.10. The forest is best or tied in every pilot city.

**Liveability (equal weights, 81 provinces):** Antalya 65 (2nd), İzmir 47
(12th), Ankara 41 (23rd), İstanbul 39 (26th), Bursa 36 (32nd), Eskişehir 35
(34th). The per-capita measures favour small, touristic provinces such as
Nevşehir, which ranks first; the model card discusses this. Across 2,000
random weightings, Antalya stays in the top 13, while Bursa ranges from 8th
to 65th. The median province moves over 23 places, which is why the ranking
lets readers set the weights (`notebooks/06_liveability.ipynb`).

**Traffic in Istanbul.** On workdays, the network's mean speed drops from 60
km/h at 04:00 to 52 km/h at 18:00. Holidays carry 24% less traffic than a
normal day, and weekends 16% less. Day-to-day traffic barely explains
measured NO₂ (r = 0.08, also after removing the weather), whereas the weather
alone explains R² = 0.46. Weekends still have 12% less NO₂. İBB's counts break
in January 2024 (about 4 million vehicles a day becomes 6.7 million), so the
notebook compares traffic only relative to a rolling median
(`notebooks/05_traffic.ipynb`).

**CAMS against stations.** CAMS tracks the day-to-day pattern well (PM2.5
r = 0.5–0.8). It underestimates PM10 and NO₂ near stations, because stations
sit by roads, so claims about unusual days rest on measurements.

## Screens

| | |
| --- | --- |
| ![Home: the 81 provinces coloured by cluster](docs/screenshots/home.png) | ![Explore: places on the Istanbul map](docs/screenshots/explore.png) |
| Home: provinces by cluster, the six pilots marked | Explore: places by category and district |
| ![Analysis: daily air quality, model and stations](docs/screenshots/analysis.png) | ![Unusual days calendar](docs/screenshots/anomalies.png) |
| Analysis: CAMS against the station network | Unusual days: DBSCAN against the other methods |
| ![Seven-day forecast with its range](docs/screenshots/forecast.png) | ![Weighted liveability ranking](docs/screenshots/compare.png) |
| Forecast: seven days with the 10–90% range | Compare: weight the dimensions, re-rank 81 provinces |
| ![Smart city report in Turkish](docs/screenshots/report.png) | |
| Report: the liveability profile, also as a PDF ([İzmir, EN](docs/sample_report_izmir_en.pdf), [Antalya, TR](docs/sample_report_antalya_tr.pdf)) | |

Figures from the analysis notebooks are in `reports/figures/`.

## Repository layout

```
pipeline/   fetch, clean and feature scripts, one per KDD step
ml/         clustering, anomaly detection, forecasting, scoring
api/        FastAPI application
worker/     scheduled jobs
web/        React + Vite + TypeScript client
notebooks/  annotated notebooks, 01_eda to 07_report
data/       raw, interim, processed (ignored) and manual (small hand-built tables)
models/     trained models (ignored)
reports/    data quality report, model cards, figures
brand/      logo kit, design tokens and the living style guide
docs/       course report, slides, screenshots
```

## Requirements

- Python 3.12 with [uv](https://docs.astral.sh/uv/)
- Node 22 or newer
- Docker with Compose v2

## Running it locally

On a clean clone, two commands bring up the whole system:

```sh
make data                   # fetch, clean and build features, then train the models
cp .env.example .env
docker compose up --build   # database, API, worker, web; loads the data on first start
```

The client is served on <http://localhost:8080> and the API documentation on
<http://localhost:8080/api/docs>. The full fetch takes an hour or more on a
home connection, mostly for the OpenStreetMap extract and the İBB traffic
files. Processing takes seconds. The forecast search takes about ten minutes.

`make data` runs two steps, which can also be run on their own:

```sh
make fetch                  # every source, then clean and build features
make process                # only rebuild data/processed and the quality report
make models                 # clustering, anomaly detection, forecasting
```

Processing writes `data/processed/daily.parquet` (one row per pilot city and
day), `features_daily.parquet` (lags, rolling means and calendar flags),
`provinces.parquet` (81 provinces) and `reports/data_quality.md`. Each model
writes a card to `reports/`. The cards are `model_card_clustering.md`,
`model_card_anomaly.md`, `model_card_forecasting.md` and
`model_card_liveability.md`.

On its first start, the `loader` service applies the schema and loads
everything into PostGIS. This takes about 20 seconds. It then runs the
worker's three jobs once, so the live forecast and the reports exist straight
away. Later starts skip the load. To reload by hand after re-running the
pipeline, use `make load`, which runs `alembic upgrade head` and then
`python -m api.load`.

The worker container refreshes the pilots every morning:

- **06:30:** stores the previous day's CAMS air quality and weather, and issues
  a seven-day forecast.
- **07:00:** scores the past week's station readings against the anomaly model.
- **07:30:** writes the day's report for each pilot in both languages.

The worker reads the trained models from `models/`. Any job can be run by
hand:

```sh
uv run python -m worker.main --once refresh   # or scan, report
```

Notebooks: `01_eda` reads `data/processed`. `02_clustering`, `03_anomaly` and
`04_forecasting` draw the figures in `reports/figures/`. `05_traffic`,
`06_liveability` and `07_report` read the database, and `07_report` also writes
the two sample PDFs in `docs/`.

For development without Docker:

```sh
uv sync                     # Python environment
DATABASE_URL=postgresql+psycopg://citypulse:change-me@127.0.0.1:5433/citypulse \
  uv run uvicorn api.main:app --reload
cd web && npm install && npm run dev
```

The dev server proxies `/api` to `http://localhost:8000`; set `API_URL` to point it
elsewhere (for example `API_URL=http://localhost:8080` to use the Compose stack).

The web client has its own checks:

```sh
cd web
npm run test                # Vitest unit tests
npx playwright install chromium
npm run e2e                 # Playwright, every page of every pilot city in TR and EN
```

The end-to-end tests run against the production build with a mocked API
(`web/e2e/mockApi.ts`), so they need neither the database nor the raw data. Small
responses are real API output in `web/e2e/fixtures/api.json`; long daily series
are generated deterministically, and the clock is fixed to 14 December 2026.

`make lint` and `make test` run the same checks as the pre-commit hooks. The API
tests create and drop their own database, `citypulse_test`, on the Compose
server (override with `TEST_DATABASE_URL`) and are skipped when it is not running.

### Continuous integration

GitHub Actions (`.github/workflows/ci.yml`) runs on every push and pull request.
It runs ruff, mypy and pytest against a PostGIS service, plus ESLint,
Prettier, tsc, Vitest and the Playwright suite. It also runs gitleaks over the
whole history, pip-audit and npm audit on the runtime dependencies, and builds
every Docker image. CodeQL scans Python, TypeScript and the workflows weekly and
on each push. Dependabot opens pull requests for security updates only, because
version bumps are made by hand against the pinned stack.

## Limitations

- **CAMS is a model.** It is complete and consistent, which suits
  forecasting, but it is coarse and underestimates roadside
  pollution. Unusual days are therefore found in station measurements, and the
  gap between the two is reported.
- **The forecast trains on reanalysis weather.** In production the target
  day's weather comes from a forecast, so live errors will be a little larger
  than the test errors.
- **Station coverage differs.** İzmir has fewer usable days (1,001), and
  Antalya's NO₂ is reported on under 60% of days, so its scan leaves NO₂ out.
- **Traffic is thin.** Hourly data exists only for Istanbul (İBB, to January
  2025). The other pilots have the TomTom 2025 summary only.
- **OpenStreetMap completeness varies.** A low count of places can mean
  incomplete mapping rather than missing facilities.
- **The Provincial Life Index (2015) is not loaded yet.** It needs a manual
  download from TÜİK into `data/manual/tuik/`. Until then, the score and the
  report say it is missing.
- **The liveability score is a description, not a verdict.** Its weights are
  a choice, and its per-capita measures favour small provinces.
- **None of this is health advice.** Official measurements are on
  havaizleme.gov.tr.

## Roadmap

- Load the TÜİK Provincial Life Index and add its health and education
  sub-indices to the amenities dimension.
- Bring hourly traffic for the other pilots as municipal open data appears.
- Add weather-forecast error to the training data so that the test errors
  match live use.
- Extend the detailed pages beyond the six pilots, starting with Kocaeli and
  Konya.

## License

Code is released under the MIT License. Data keeps the licence of its source; see
the data sources section.
