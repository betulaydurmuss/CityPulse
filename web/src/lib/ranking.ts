import { DIMENSIONS, type Dimension, type ProvinceScore } from "./api";

export type Weights = Record<Dimension, number>;

export const EQUAL_WEIGHTS: Weights = {
  amenities: 20,
  transport: 20,
  environment: 20,
  social: 20,
  trend: 20,
};

export interface Ranked {
  plate: number;
  name: string;
  score: number;
  rank: number;
}

/**
 * Weighted mean of the dimensions each province has, as the API computes the
 * equal-weight score; provinces are then ranked, best first. A province with
 * no weighted dimension gets no score and is left out.
 */
export function rankProvinces(rows: readonly ProvinceScore[], weights: Weights): Ranked[] {
  const scored = rows.flatMap((row) => {
    let total = 0;
    let weight = 0;
    for (const d of DIMENSIONS) {
      const value = row[d];
      if (value === null || weights[d] <= 0) continue;
      total += weights[d] * value;
      weight += weights[d];
    }
    return weight > 0 ? [{ plate: row.plate, name: row.name, score: total / weight }] : [];
  });
  scored.sort((a, b) => b.score - a.score || a.plate - b.plate);
  return scored.map((row, i) => ({ ...row, rank: i + 1 }));
}
