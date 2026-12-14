import { describe, expect, it } from "vitest";

import type { ProvinceScore } from "./api";
import { EQUAL_WEIGHTS, rankProvinces } from "./ranking";

const rows: ProvinceScore[] = [
  {
    plate: 1,
    name: "A",
    overall: 0,
    amenities: 90,
    transport: null,
    environment: 10,
    social: 50,
    trend: null,
  },
  {
    plate: 2,
    name: "B",
    overall: 0,
    amenities: 10,
    transport: null,
    environment: 90,
    social: 50,
    trend: null,
  },
  {
    plate: 34,
    name: "C",
    overall: 0,
    amenities: 50,
    transport: 80,
    environment: 20,
    social: 50,
    trend: 40,
  },
];

describe("rankProvinces", () => {
  it("averages only the dimensions a province has", () => {
    const ranked = rankProvinces(rows, EQUAL_WEIGHTS);
    expect(ranked.map((r) => [r.plate, r.score])).toEqual([
      [1, 50],
      [2, 50],
      [34, 48],
    ]);
    expect(ranked.map((r) => r.rank)).toEqual([1, 2, 3]);
  });

  it("follows the weights", () => {
    const green = rankProvinces(rows, { ...EQUAL_WEIGHTS, environment: 100 });
    expect(green[0]?.plate).toBe(2);
    const services = rankProvinces(rows, { ...EQUAL_WEIGHTS, amenities: 100 });
    expect(services[0]?.plate).toBe(1);
  });

  it("drops provinces with nothing weighted", () => {
    const onlyTrend = rankProvinces(rows, {
      amenities: 0,
      transport: 0,
      environment: 0,
      social: 0,
      trend: 50,
    });
    expect(onlyTrend.map((r) => r.plate)).toEqual([34]);
  });
});
