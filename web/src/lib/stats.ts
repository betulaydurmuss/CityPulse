/** Small, pure helpers for the analysis screens. Tested in stats.test.ts. */

export type AqBand = "good" | "moderate" | "sensitive" | "unhealthy" | "very-unhealthy";

/**
 * European AQI bands (EEA): good ≤ 20, fair ≤ 40, moderate ≤ 60, poor ≤ 80,
 * very poor above. They map onto the brand's five-step status scale.
 */
export function aqiBand(aqi: number): AqBand {
  if (aqi <= 20) return "good";
  if (aqi <= 40) return "moderate";
  if (aqi <= 60) return "sensitive";
  if (aqi <= 80) return "unhealthy";
  return "very-unhealthy";
}

export function mean(values: readonly (number | null)[]): number | null {
  const present = values.filter((v): v is number => v !== null && Number.isFinite(v));
  if (present.length === 0) return null;
  return present.reduce((sum, v) => sum + v, 0) / present.length;
}

export function quantile(sorted: readonly number[], q: number): number {
  if (sorted.length === 0) return Number.NaN;
  const position = (sorted.length - 1) * q;
  const lower = Math.floor(position);
  const upper = Math.ceil(position);
  const a = sorted[lower] ?? Number.NaN;
  const b = sorted[upper] ?? Number.NaN;
  return a + (b - a) * (position - lower);
}

export interface BoxStats {
  min: number;
  q1: number;
  median: number;
  q3: number;
  max: number;
  n: number;
}

/** Five-number summary; whiskers stop at the 2nd and 98th percentiles. */
export function boxStats(values: readonly (number | null)[]): BoxStats | null {
  const sorted = values
    .filter((v): v is number => v !== null && Number.isFinite(v))
    .sort((a, b) => a - b);
  if (sorted.length === 0) return null;
  return {
    min: quantile(sorted, 0.02),
    q1: quantile(sorted, 0.25),
    median: quantile(sorted, 0.5),
    q3: quantile(sorted, 0.75),
    max: quantile(sorted, 0.98),
    n: sorted.length,
  };
}

/** Mean of a value per group key, groups in the order of ``keys``. */
export function groupMean<T>(
  rows: readonly T[],
  key: (row: T) => number,
  value: (row: T) => number | null,
  keys: readonly number[],
): { key: number; value: number | null }[] {
  const buckets = new Map<number, (number | null)[]>();
  for (const row of rows) {
    const k = key(row);
    const bucket = buckets.get(k) ?? [];
    bucket.push(value(row));
    buckets.set(k, bucket);
  }
  return keys.map((k) => ({ key: k, value: mean(buckets.get(k) ?? []) }));
}

/** Month 1-12 and ISO weekday 1-7 (Monday = 1) of a YYYY-MM-DD string. */
export function month(isoDate: string): number {
  return Number(isoDate.slice(5, 7));
}

export function weekday(isoDate: string): number {
  const day = new Date(`${isoDate}T00:00:00Z`).getUTCDay();
  return day === 0 ? 7 : day;
}

/** National position from a rank among ``of`` provinces, 100 = highest value. */
export function percentile(rank: number, of: number): number {
  if (of <= 1) return 100;
  return Math.round((100 * (of - rank)) / (of - 1));
}

export function addDays(isoDate: string, days: number): string {
  const date = new Date(`${isoDate}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

export function mae(pairs: readonly [number | null, number | null][]): number | null {
  const errors = pairs
    .filter((p): p is [number, number] => p[0] !== null && p[1] !== null)
    .map(([a, b]) => Math.abs(a - b));
  return mean(errors);
}
