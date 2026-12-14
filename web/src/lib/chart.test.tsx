import { describe, expect, it } from "vitest";

import { asText, monthTicks } from "./chart";

describe("monthTicks", () => {
  it("returns the first date of each month, every n-th month", () => {
    const dates = [
      "2026-01-30",
      "2026-01-31",
      "2026-02-01",
      "2026-02-02",
      "2026-03-05",
      "2026-04-01",
    ];
    expect(monthTicks(dates)).toEqual(["2026-01-30", "2026-02-01", "2026-03-05", "2026-04-01"]);
    expect(monthTicks(dates, 2)).toEqual(["2026-01-30", "2026-03-05"]);
  });
});

describe("asText", () => {
  it("keeps strings and numbers and drops anything else", () => {
    expect(asText("2026-12-14")).toBe("2026-12-14");
    expect(asText(3)).toBe("3");
    expect(asText({})).toBe("");
  });
});
