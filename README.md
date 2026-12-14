# CityPulse

City discovery, analysis and decision support for Turkish cities.

CityPulse is a Data Mining course project. It starts with six pilot cities —
Istanbul, Ankara, Izmir, Bursa, Antalya and Eskişehir — and places them against
all 81 provinces wherever the data allows it.

> Work in progress. The sections below describe the intended system; each one is
> filled in as the corresponding part is built.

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

To be completed.

## Results

To be completed.

## Screens

To be completed.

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

Data first. The full fetch takes an hour or more on a home connection, mostly
the OpenStreetMap extract and the İBB traffic files; processing takes seconds.

```sh
make data                   # fetch every source, then clean and build features
make process                # only rebuild data/processed and the quality report
```

The processing steps write `data/processed/daily.parquet` (one row per pilot
city and day), `features_daily.parquet` (lags, rolling means, calendar flags),
`provinces.parquet` (81 provinces) and `reports/data_quality.md`. The
exploratory notebook is `notebooks/01_eda.ipynb`.

Then the models. Clustering and anomaly detection take seconds; the forecast
takes about ten minutes, most of it the Random Forest search.

```sh
make models
```

Each model writes a card to `reports/`: `model_card_clustering.md`,
`model_card_anomaly.md` and `model_card_forecasting.md`. The notebooks
`02_clustering`, `03_anomaly` and `04_forecasting` draw the figures in
`reports/figures/`.

Then the database. Start it, apply the schema and load everything above
(about 20 seconds):

```sh
docker compose up -d db
make load                   # alembic upgrade head, then python -m api.load
```

The worker container refreshes the pilots every morning: at 06:30 it stores
the previous day's CAMS air quality and weather and issues a seven-day forecast;
at 07:00 it scores the past week's station readings against the anomaly model.
It reads the trained models from `models/`. Either job can be run by hand:

```sh
uv run python -m worker.main --once refresh
uv run python -m worker.main --once scan
```

Then the application:

```sh
cp .env.example .env
docker compose up --build
```

The client is served on <http://localhost:8080> and the API documentation on
<http://localhost:8080/api/docs>.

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

## Limitations

To be completed.

## Roadmap

To be completed.

## License

Code is released under the MIT License. Data keeps the licence of its source; see
the data sources section.
