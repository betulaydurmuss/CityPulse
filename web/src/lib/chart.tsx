/** Shared chart styling: recessive axes and grid, per the brand's chart rules. */
export const AXIS = { stroke: "#5b6673", fontSize: 12 };
export const GRID = "#dde2e6";
export const TODAY = new Date().toISOString().slice(0, 10);

/** Recharts passes labels as unknown; only strings are dates here. */
export function asText(value: unknown): string {
  return typeof value === "string" || typeof value === "number" ? String(value) : "";
}

/** First day of each month present in a list of YYYY-MM-DD dates, for axis ticks. */
export function monthTicks(dates: readonly string[], every = 1): string[] {
  const seen = new Set<string>();
  const ticks: string[] = [];
  for (const date of dates) {
    const key = date.slice(0, 7);
    if (seen.has(key)) continue;
    seen.add(key);
    if ((seen.size - 1) % every === 0) ticks.push(date);
  }
  return ticks;
}

/** Legend entries in the text ink; the coloured marker beside them carries identity. */
export function legendText(value: unknown) {
  return <span style={{ color: "#1b2430" }}>{asText(value)}</span>;
}
