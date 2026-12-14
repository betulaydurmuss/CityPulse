import type { Page, Route } from "@playwright/test";

import fixtures from "./fixtures/api.json" with { type: "json" };

/**
 * A stand-in for the CityPulse API so the end-to-end tests need neither the
 * database nor the (uncommitted) raw data. Small responses - cities, clusters,
 * model cards - are real API output saved in fixtures/api.json; long daily
 * series and geometries are generated deterministically here.
 */

export const NOW = new Date("2026-12-14T09:00:00Z");
const LAST_DAY = "2026-12-13";

interface CityRow {
  plate: number;
  name: string;
  lat: number;
  lon: number;
}

const saved = fixtures as Record<string, unknown>;
const cities = saved["/api/cities"] as CityRow[];

function day(iso: string, offset: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + offset);
  return d.toISOString().slice(0, 10);
}

function days(start: string, end: string): string[] {
  const out: string[] = [];
  for (let d = start; d <= end; d = day(d, 1)) out.push(d);
  return out;
}

/** Smooth, repeatable values: a winter peak plus a weekly ripple. */
function wave(date: string, plate: number, base: number, swing: number): number {
  const t = new Date(`${date}T00:00:00Z`).getTime() / 86_400_000;
  const season = Math.cos((2 * Math.PI * (t - 15)) / 365.25);
  const week = Math.sin((2 * Math.PI * t) / 7 + plate);
  return Math.round((base + swing * season + 0.2 * swing * week) * 10) / 10;
}

function square(lon: number, lat: number, half: number) {
  return {
    type: "Polygon" as const,
    coordinates: [
      [
        [lon - half, lat - half],
        [lon + half, lat - half],
        [lon + half, lat + half],
        [lon - half, lat + half],
        [lon - half, lat - half],
      ],
    ],
  };
}

function city(plate: number): CityRow {
  const row = cities.find((c) => c.plate === plate);
  if (!row) throw new Error(`no city ${String(plate)}`);
  return row;
}

function airQuality(plate: number, start: string, end: string, source: string) {
  const shift = source === "station" ? -2 : 0;
  return days(start, end > LAST_DAY ? LAST_DAY : end).map((date) => ({
    date,
    pm2_5: wave(date, plate, 18 + shift, 10),
    pm10: wave(date, plate, 32 + shift, 14),
    nitrogen_dioxide: wave(date, plate, 28, 9),
    ozone: wave(date, plate, 55, -20),
    sulphur_dioxide: wave(date, plate, 6, 3),
    carbon_monoxide: wave(date, plate, 600, 250),
    dust: wave(date, plate, 8, 4),
    european_aqi: wave(date, plate, 30, 12),
  }));
}

function weather(plate: number, start: string, end: string) {
  return days(start, end).map((date) => ({
    date,
    temperature_mean: wave(date, plate, 15, -10),
    temperature_min: wave(date, plate, 10, -9),
    temperature_max: wave(date, plate, 20, -11),
    humidity_mean: wave(date, plate, 65, 10),
    precipitation_sum: wave(date, plate, 1.5, 1.2),
    wind_speed_mean: wave(date, plate, 11, 2),
    wind_direction: 200,
    pressure_mean: 1015,
    blh_mean: wave(date, plate, 700, -250),
  }));
}

const METHODS = ["dbscan", "isolation_forest", "lof", "iqr", "zscore"] as const;

function anomalies(plate: number) {
  const out: { date: string; method: string; score: number; cause: string | null }[] = [];
  for (const [i, date] of ["2025-01-12", "2025-12-20", "2026-02-03", "2026-12-10"].entries()) {
    for (const method of METHODS.slice(0, 2 + ((i + plate) % 4))) {
      out.push({
        date,
        method,
        score: 1.4 + i / 10,
        cause: method === "dbscan" ? "heating season" : null,
      });
    }
  }
  return out;
}

function forecast(plate: number, target: string) {
  const base = target === "pm2_5" ? 18 : 30;
  return {
    plate,
    target,
    kind: "live",
    origin_date: LAST_DAY,
    points: [1, 2, 3, 4, 5, 6, 7].map((horizon) => {
      const value = wave(day(LAST_DAY, horizon), plate, base, 8);
      return {
        horizon,
        target_date: day(LAST_DAY, horizon),
        value,
        low: value - 4,
        high: value + 5,
      };
    }),
  };
}

function backtest(plate: number) {
  return days("2026-06-01", "2026-11-30").map((date) => {
    const actual = wave(date, plate, 18, 8);
    return {
      target_date: date,
      actual,
      persistence: wave(day(date, -1), plate, 18, 8),
      seasonal_naive: wave(day(date, -7), plate, 18, 8),
      linear: actual + 1.5,
      ridge: actual + 1.4,
      random_forest: actual + 0.8,
      low: actual - 3,
      high: actual + 4,
    };
  });
}

function provinces() {
  const members = (saved["/api/clusters"] as { members: { plate: number; cluster: number }[] })
    .members;
  return {
    type: "FeatureCollection",
    features: cities.map((c) => ({
      type: "Feature",
      geometry: square(c.lon, c.lat, 0.3),
      properties: {
        ...c,
        cluster: members.find((m) => m.plate === c.plate)?.cluster ?? null,
      },
    })),
  };
}

function districts(plate: number) {
  const { lat, lon } = city(plate);
  return {
    type: "FeatureCollection",
    features: [0, 1, 2, 3].map((i) => ({
      type: "Feature",
      geometry: square(lon + (i % 2) * 0.2 - 0.1, lat + Math.floor(i / 2) * 0.2 - 0.1, 0.1),
      properties: {
        name: `District ${String(i + 1)}`,
        area_km2: 120,
        pois: 400 - i * 50,
        green_m2: 1e5,
      },
    })),
  };
}

function pois(plate: number, categories: string[]) {
  const { lat, lon } = city(plate);
  return {
    type: "FeatureCollection",
    features: categories.flatMap((category, c) =>
      [0, 1, 2].map((i) => ({
        type: "Feature",
        geometry: { type: "Point", coordinates: [lon + i * 0.02, lat + c * 0.02] },
        properties: {
          id: plate * 1000 + c * 10 + i,
          category,
          name: `${category} ${String(i + 1)}`,
          name_en: null,
          district: "District 1",
          wikidata: null,
        },
      })),
    ),
  };
}

const DIMENSION_KEYS = ["amenities", "transport", "environment", "social", "trend"] as const;
const PILOT_PLATES = [34, 6, 35, 16, 7, 26];

function liveability() {
  return cities
    .map((c) => {
      const dims = Object.fromEntries(
        DIMENSION_KEYS.map((d, i) => [
          d,
          (d === "trend" || d === "transport") && !PILOT_PLATES.includes(c.plate)
            ? null
            : (c.plate * (i + 3)) % 97,
        ]),
      ) as Record<(typeof DIMENSION_KEYS)[number], number | null>;
      const present = Object.values(dims).filter((v): v is number => v !== null);
      const overall = present.reduce((a, b) => a + b, 0) / present.length;
      return { plate: c.plate, name: c.name, overall, ...dims };
    })
    .sort((a, b) => b.overall - a.overall);
}

/** A report with the API's shape; the text itself is the server's job. */
function report(plate: number, lang: string) {
  const { name } = city(plate);
  const en = lang === "en";
  const dims = DIMENSION_KEYS.map((key, i) => ({
    key,
    label: key,
    score: 20 + i * 12,
    better_than: 40,
    rank: i + 3,
    of: key === "trend" ? 6 : 81,
    scope: key === "trend" ? "6" : "81",
  }));
  const point = (key: string, value: string) => ({
    key,
    label: key,
    value,
    mean: "1",
    score: 50,
    better_than: 50,
    scope: "81",
  });
  const fc = forecast(plate, "pm2_5");
  return {
    plate,
    name,
    lang,
    title: en ? "Smart city report" : "Akıllı şehir raporu",
    generated_at: "2026-12-14T07:30:00+03:00",
    data_period: { start: "2023-01-01", end: LAST_DAY },
    overall: 41.3,
    overall_rank: 23,
    overall_of: 81,
    cluster: "group",
    similar: ["Kocaeli", "Yalova", "İzmir"],
    aqi: { value: 31, band: "fair", date: LAST_DAY },
    dimensions: dims,
    strengths: [point("park_per_100k", "52.6"), point("museum_per_100k", "2.6")],
    weaknesses: [point("pm2_5_mean", "22.3 µg/m³"), point("hospital_per_100k", "1.7")],
    anomalies: [{ date: "2026-12-10", causes: "heating season" }],
    forecast: {
      live: true,
      origin: LAST_DAY,
      points: fc.points,
      past: airQuality(plate, day(LAST_DAY, -29), LAST_DAY, "model").map((d) => ({
        date: d.date,
        pm2_5: d.pm2_5,
      })),
      mae: 2.91,
    },
    sections: ["summary", "profile", "strengths", "environment", "forecast", "sources"].map(
      (id) => ({ id, title: id, paragraphs: [`${name} ${id} ${lang}`] }),
    ),
    sources: [{ indicator: "pm2_5_mean", label: "PM2.5", source: "CAMS", year: 2025 }],
  };
}

/** The response for one API path, or undefined for a 404. */
export function respond(url: URL): unknown {
  const key = url.pathname + url.search;
  if (key in saved) return saved[key];
  const q = url.searchParams;
  const start = q.get("start") ?? day(LAST_DAY, -90);
  const end = q.get("end") ?? LAST_DAY;
  if (url.pathname === "/api/map/provinces") return provinces();
  if (url.pathname === "/api/liveability") return liveability();
  const m = /^\/api\/cities\/(\d+)\/(.+)$/.exec(url.pathname);
  if (!m) return undefined;
  const plate = Number(m[1]);
  switch (m[2]) {
    case "air-quality":
      return airQuality(plate, start, end, q.get("source") ?? "model");
    case "weather":
      return weather(plate, start, end);
    case "anomalies":
      return anomalies(plate);
    case "forecast":
      return forecast(plate, q.get("target") ?? "pm2_5");
    case "forecast/backtest":
      return backtest(plate);
    case "districts":
      return districts(plate);
    case "pois":
      return pois(plate, q.getAll("category"));
    case "report":
      return report(plate, q.get("lang") ?? "tr");
    case "pois/summary":
      return [{ category: "museum", count: 12 }];
    default:
      return undefined;
  }
}

/** Serve the API from the mock, an empty style for the basemap, and fix the clock. */
export async function mockApi(
  page: Page,
  overrides: Record<string, (route: Route) => unknown> = {},
) {
  await page.clock.setFixedTime(NOW);
  await page.route("https://tiles.openfreemap.org/**", (route) =>
    route.fulfill({ json: { version: 8, sources: {}, layers: [] } }),
  );
  await page.route("**/api/**", async (route) => {
    const url = new URL(route.request().url());
    const override = Object.entries(overrides).find(([path]) => url.pathname === path);
    if (override) {
      await override[1](route);
      return;
    }
    const body = respond(url);
    await (body === undefined
      ? route.fulfill({ status: 404, json: { detail: "Not found" } })
      : route.fulfill({ json: body }));
  });
}
