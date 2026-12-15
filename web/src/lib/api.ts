/**
 * Typed client for the CityPulse API. Types mirror the pydantic response
 * models in api/routes; every hook is a TanStack Query wrapper.
 */
import { useQuery, type UseQueryResult } from "@tanstack/react-query";
import type { FeatureCollection, Geometry } from "geojson";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

type Params = Record<string, string | number | boolean | readonly string[] | undefined>;

export async function getJson<T>(path: string, params: Params = {}): Promise<T> {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined) continue;
    if (Array.isArray(value)) {
      for (const item of value as readonly string[]) search.append(key, item);
    } else {
      search.append(key, String(value));
    }
  }
  const query = search.toString();
  const response = await fetch(`/api${path}${query ? `?${query}` : ""}`, {
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    let detail = `HTTP ${String(response.status)}`;
    try {
      const body = (await response.json()) as { detail?: unknown };
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      // keep the status text
    }
    throw new ApiError(response.status, detail);
  }
  return (await response.json()) as T;
}

export type Lang = "tr" | "en";
export type FeatureCollectionOf<P> = FeatureCollection<Geometry, P>;
export type Target = "pm2_5" | "european_aqi";

export interface City {
  plate: number;
  name: string;
  nuts1: string;
  is_pilot: boolean;
  population: number | null;
  population_year: number | null;
  area_km2: number | null;
  density: number | null;
  lat: number;
  lon: number;
  cluster: number | null;
  cluster_label_en: string | null;
  cluster_label_tr: string | null;
}

export interface Indicator {
  indicator: string;
  value: number | null;
  year: number;
  source: string;
  rank: number;
  of: number;
}

export interface CityDetail extends City {
  text: { title: string; extract: string; url: string; licence: string } | null;
  indicators: Indicator[];
  similar: { plate: number; name: string; distance: number }[];
  traffic: {
    congestion_pct: number | null;
    travel_time_10km_s: number | null;
    rush_hour_speed_kmh: number | null;
    distance_15min_km: number | null;
    source_url: string | null;
    retrieved: string | null;
  } | null;
}

export interface AirQualityDay {
  date: string;
  pm10: number | null;
  pm2_5: number | null;
  nitrogen_dioxide: number | null;
  ozone: number | null;
  sulphur_dioxide: number | null;
  carbon_monoxide: number | null;
  dust: number | null;
  european_aqi: number | null;
}

export interface WeatherDay {
  date: string;
  temperature_mean: number | null;
  temperature_min: number | null;
  temperature_max: number | null;
  humidity_mean: number | null;
  precipitation_sum: number | null;
  wind_speed_mean: number | null;
  wind_direction: number | null;
  pressure_mean: number | null;
  blh_mean: number | null;
}

export interface Anomaly {
  date: string;
  method: string;
  score: number | null;
  cause: string | null;
}

export interface Forecast {
  plate: number;
  target: Target;
  kind: "live" | "backtest";
  origin_date: string;
  points: {
    horizon: number;
    target_date: string;
    value: number;
    low: number | null;
    high: number | null;
  }[];
}

export interface BacktestDay {
  target_date: string;
  actual: number | null;
  persistence: number | null;
  seasonal_naive: number | null;
  linear: number | null;
  ridge: number | null;
  random_forest: number | null;
  low: number | null;
  high: number | null;
}

export interface Clusters {
  trained_on: string;
  members: {
    plate: number;
    name: string;
    cluster: number;
    ward_cluster: number | null;
    label_en: string | null;
    label_tr: string | null;
    pc1: number | null;
    pc2: number | null;
    distance: number | null;
  }[];
  profiles: {
    cluster: number;
    indicator: string;
    mean: number | null;
    national_mean: number | null;
  }[];
}

export interface CategoryCount {
  category: string;
  count: number;
  per_100k: number | null;
}

export interface ModelRun {
  task: string;
  trained_on: string;
  summary: Record<string, string | number | null>[];
  card: string;
}

export interface TrafficCity {
  plate: number;
  name: string;
  congestion_pct: number | null;
  travel_time_10km_s: number | null;
  rush_hour_speed_kmh: number | null;
  distance_15min_km: number | null;
  source_url: string | null;
}

export interface PoiProperties {
  id: number;
  category: string;
  name: string | null;
  name_en: string | null;
  district: string | null;
  wikidata: string | null;
}

export interface ProvinceProperties {
  plate: number;
  name: string;
  is_pilot: boolean;
  cluster: number | null;
  cluster_label_en: string | null;
  cluster_label_tr: string | null;
}

export interface DistrictProperties {
  name: string;
  area_km2: number | null;
  pois: number;
  green_m2: number;
}

const HOUR = 60 * 60 * 1000;

function useApi<T>(key: readonly unknown[], path: string, params: Params = {}, enabled = true) {
  return useQuery<T, ApiError>({
    queryKey: [...key, params],
    queryFn: () => getJson<T>(path, params),
    staleTime: HOUR,
    enabled,
  });
}

export const useCities = (): UseQueryResult<City[], ApiError> =>
  useApi<City[]>(["cities"], "/cities");

export const useCity = (plate: number | undefined, lang: Lang) =>
  useApi<CityDetail>(["city", plate], `/cities/${String(plate)}`, { lang }, plate !== undefined);

export const useProvinces = () =>
  useApi<FeatureCollectionOf<ProvinceProperties>>(["provinces"], "/map/provinces");

export const useDistricts = (plate: number) =>
  useApi<FeatureCollectionOf<DistrictProperties>>(
    ["districts", plate],
    `/cities/${String(plate)}/districts`,
  );

export const usePois = (plate: number, categories: readonly string[]) =>
  useApi<FeatureCollectionOf<PoiProperties>>(
    ["pois", plate],
    `/cities/${String(plate)}/pois`,
    { category: categories, limit: 5000 },
    categories.length > 0,
  );

export const usePoiSummary = (plate: number) =>
  useApi<CategoryCount[]>(["poi-summary", plate], `/cities/${String(plate)}/pois/summary`);

export const useAirQuality = (
  plate: number,
  source: "model" | "station",
  start?: string,
  end?: string,
  enabled = true,
) =>
  useApi<AirQualityDay[]>(
    ["air", plate],
    `/cities/${String(plate)}/air-quality`,
    { source, start, end },
    enabled,
  );

export const useWeather = (plate: number, start?: string, end?: string) =>
  useApi<WeatherDay[]>(["weather", plate], `/cities/${String(plate)}/weather`, { start, end });

export const useAnomalies = (plate: number) =>
  useApi<Anomaly[]>(["anomalies", plate], `/cities/${String(plate)}/anomalies`, {
    start: "2023-01-01",
  });

export const useForecast = (plate: number, target: Target) =>
  useApi<Forecast>(["forecast", plate], `/cities/${String(plate)}/forecast`, { target });

export const useBacktest = (plate: number, target: Target, horizon: number) =>
  useApi<BacktestDay[]>(["backtest", plate], `/cities/${String(plate)}/forecast/backtest`, {
    target,
    horizon,
  });

export const useClusters = () => useApi<Clusters>(["clusters"], "/clusters");

export const useModelRun = (task: "clustering" | "anomaly" | "forecasting") =>
  useApi<ModelRun>(["model", task], `/models/${task}`);

export const useTrafficSummary = () => useApi<TrafficCity[]>(["traffic"], "/traffic/summary");

export const useTrafficProfile = (plate: number, enabled: boolean) =>
  useApi<
    { day_type: string; hour: number; avg_speed_kmh: number | null; vehicles: number | null }[]
  >(["traffic-profile", plate], `/cities/${String(plate)}/traffic/profile`, {}, enabled);

export interface ReportDimension {
  key: string;
  label: string;
  score: number;
  better_than: number;
  rank: number;
  of: number;
  scope: string;
}

export interface ReportIndicator {
  key: string;
  label: string;
  value: string;
  mean: string;
  score: number;
  better_than: number;
  scope: string;
}

export interface CityReport {
  plate: number;
  name: string;
  lang: Lang;
  title: string;
  generated_at: string;
  data_period: { start: string | null; end: string | null };
  overall: number;
  overall_rank: number;
  overall_of: number;
  cluster: string | null;
  similar: string[];
  aqi: { value: number; band: string; date: string } | null;
  dimensions: ReportDimension[];
  strengths: ReportIndicator[];
  weaknesses: ReportIndicator[];
  anomalies: { date: string; causes: string }[];
  forecast: {
    live: boolean;
    origin: string;
    points: Forecast["points"];
    past: { date: string; pm2_5: number | null }[];
    mae: number | null;
  } | null;
  sections: { id: string; title: string; paragraphs: string[] }[];
  sources: { indicator: string; label: string; source: string; year: number }[];
}

export const DIMENSIONS = ["amenities", "transport", "environment", "social", "trend"] as const;
export type Dimension = (typeof DIMENSIONS)[number];

export type ProvinceScore = { plate: number; name: string; overall: number } & Record<
  Dimension,
  number | null
>;

export const useReport = (plate: number, lang: Lang) =>
  useApi<CityReport>(["report", plate, lang], `/cities/${String(plate)}/report`, { lang });

export const useLiveability = () => useApi<ProvinceScore[]>(["liveability"], "/liveability");

export const reportPdfUrl = (plate: number, lang: Lang) =>
  `/api/cities/${String(plate)}/report.pdf?lang=${lang}`;
