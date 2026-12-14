import { describe, expect, it } from "vitest";

import {
  addDays,
  aqiBand,
  boxStats,
  groupMean,
  mae,
  mean,
  month,
  percentile,
  quantile,
  weekday,
} from "./stats";

describe("aqiBand", () => {
  it("uses the EEA thresholds, inclusive at the top", () => {
    expect([0, 20, 21, 40, 41, 60, 61, 80, 81].map(aqiBand)).toEqual([
      "good",
      "good",
      "moderate",
      "moderate",
      "sensitive",
      "sensitive",
      "unhealthy",
      "unhealthy",
      "very-unhealthy",
    ]);
  });
});

describe("mean and quantile", () => {
  it("skips missing and non-finite values", () => {
    expect(mean([1, null, 3, Number.NaN])).toBe(2);
    expect(mean([null])).toBeNull();
  });

  it("interpolates linearly between order statistics", () => {
    expect(quantile([1, 2, 3, 4], 0.5)).toBe(2.5);
    expect(quantile([10], 0.9)).toBe(10);
    expect(quantile([], 0.5)).toBeNaN();
  });
});

describe("boxStats", () => {
  it("summarises 1..101 with 2nd/98th percentile whiskers", () => {
    const values = Array.from({ length: 101 }, (_, i) => i + 1);
    expect(boxStats([...values, null])).toEqual({
      min: 3,
      q1: 26,
      median: 51,
      q3: 76,
      max: 99,
      n: 101,
    });
  });

  it("returns null without data", () => {
    expect(boxStats([null, null])).toBeNull();
  });
});

describe("groupMean", () => {
  it("returns one entry per key, in key order, null when empty", () => {
    const rows = [
      { m: 1, v: 10 },
      { m: 1, v: 20 },
      { m: 3, v: 5 },
    ];
    expect(
      groupMean(
        rows,
        (r) => r.m,
        (r) => r.v,
        [1, 2, 3],
      ),
    ).toEqual([
      { key: 1, value: 15 },
      { key: 2, value: null },
      { key: 3, value: 5 },
    ]);
  });
});

describe("dates", () => {
  it("reads month and ISO weekday in UTC", () => {
    expect(month("2026-12-14")).toBe(12);
    expect(weekday("2026-12-14")).toBe(1);
    expect(weekday("2026-12-13")).toBe(7);
  });

  it("adds days across month and year ends", () => {
    expect(addDays("2026-12-31", 1)).toBe("2027-01-01");
    expect(addDays("2024-03-01", -1)).toBe("2024-02-29");
  });
});

describe("percentile and mae", () => {
  it("maps rank 1 to 100 and the last rank to 0", () => {
    expect(percentile(1, 81)).toBe(100);
    expect(percentile(81, 81)).toBe(0);
    expect(percentile(41, 81)).toBe(50);
    expect(percentile(1, 1)).toBe(100);
  });

  it("ignores pairs with a missing side", () => {
    expect(
      mae([
        [1, 2],
        [null, 5],
        [4, 1],
      ]),
    ).toBe(2);
  });
});
