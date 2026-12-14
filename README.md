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

To be completed in the data collection sprint. Raw data is never committed; every
source has a fetch script under `pipeline/` that rebuilds it.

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

```sh
cp .env.example .env
docker compose up --build
```

The client is served on <http://localhost:8080> and the API documentation on
<http://localhost:8080/api/docs>.

For development without Docker:

```sh
uv sync                     # Python environment
uv run uvicorn api.main:app --reload
cd web && npm install && npm run dev
```

`make lint` and `make test` run the same checks as the pre-commit hooks.

## Limitations

To be completed.

## Roadmap

To be completed.

## License

Code is released under the MIT License. Data keeps the licence of its source; see
the data sources section.
