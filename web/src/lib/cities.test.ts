import { describe, expect, it } from "vitest";

import {
  clusterColor,
  CLUSTER_HEX,
  fold,
  OTHER_HEX,
  pilotByPlate,
  pilotBySlug,
  PILOTS,
} from "./cities";

describe("pilot lookup", () => {
  it("finds every pilot by slug and plate", () => {
    for (const pilot of PILOTS) {
      expect(pilotBySlug(pilot.slug)).toBe(pilot);
      expect(pilotByPlate(pilot.plate)).toBe(pilot);
    }
    expect(PILOTS.map((p) => p.plate)).toEqual([34, 6, 35, 16, 7, 26]);
    expect(pilotBySlug("konya")).toBeUndefined();
    expect(pilotBySlug(undefined)).toBeUndefined();
  });
});

describe("fold", () => {
  it("matches Turkish names typed without diacritics", () => {
    expect(fold("Eskişehir")).toBe("eskisehir");
    expect(fold("İSTANBUL")).toBe("istanbul");
    expect(fold("Iğdır")).toBe("igdir");
    expect(fold("Çanakkale")).toBe("canakkale");
  });
});

describe("clusterColor", () => {
  it("maps 0-based cluster ids to the fixed order and grey for unknown", () => {
    expect(clusterColor(0)).toBe(CLUSTER_HEX[0]);
    expect(clusterColor(3)).toBe(CLUSTER_HEX[3]);
    expect(clusterColor(9)).toBe(OTHER_HEX);
    expect(clusterColor(null)).toBe(OTHER_HEX);
  });
});

describe("all provinces", () => {
  it("has 81 provinces with unique slugs, and the pilots keep their colours", async () => {
    const { CITIES, cityBySlug } = await import("./cities");
    expect(CITIES).toHaveLength(81);
    expect(new Set(CITIES.map((c) => c.slug)).size).toBe(81);
    expect(cityBySlug("istanbul")?.colorVar).toBe("--cp-city-34");
    expect(cityBySlug("kahramanmaras")?.isPilot).toBe(false);
  });
});
