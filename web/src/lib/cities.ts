import { PROVINCE_LIST } from "./provinces";

/**
 * A province with a detail page: URL slug, plate code, chart colour and
 * whether it is one of the six pilots (station and traffic data exist only
 * for those).
 */
export interface Pilot {
  slug: string;
  plate: number;
  name: string;
  colorVar: string;
  isPilot: boolean;
}

export const PILOTS: readonly Pilot[] = [
  { slug: "istanbul", plate: 34, name: "İstanbul", colorVar: "--cp-city-34", isPilot: true },
  { slug: "ankara", plate: 6, name: "Ankara", colorVar: "--cp-city-06", isPilot: true },
  { slug: "izmir", plate: 35, name: "İzmir", colorVar: "--cp-city-35", isPilot: true },
  { slug: "bursa", plate: 16, name: "Bursa", colorVar: "--cp-city-16", isPilot: true },
  { slug: "antalya", plate: 7, name: "Antalya", colorVar: "--cp-city-07", isPilot: true },
  { slug: "eskisehir", plate: 26, name: "Eskişehir", colorVar: "--cp-city-26", isPilot: true },
];

/** All 81 provinces; the pilots keep their own colours, the rest share one. */
export const CITIES: readonly Pilot[] = PROVINCE_LIST.map(
  (p) =>
    PILOTS.find((pilot) => pilot.plate === p.plate) ?? {
      ...p,
      colorVar: "--cp-city-other",
      isPilot: false,
    },
);

/** Hex values of the city palette, for chart libraries that need literals. */
export const CITY_HEX: Readonly<Record<number, string>> = {
  34: "#257de0",
  6: "#f47230",
  35: "#00b894",
  16: "#f2a600",
  7: "#ee7fac",
  26: "#008a17",
};
export const OTHER_HEX = "#8a94a0";

export function pilotBySlug(slug: string | undefined): Pilot | undefined {
  return PILOTS.find((p) => p.slug === slug);
}

export function pilotByPlate(plate: number): Pilot | undefined {
  return PILOTS.find((p) => p.plate === plate);
}

export function cityBySlug(slug: string | undefined): Pilot | undefined {
  return CITIES.find((c) => c.slug === slug);
}

export function cityByPlate(plate: number): Pilot | undefined {
  return CITIES.find((c) => c.plate === plate);
}

/** Lower-case, accent-free form for search: "İzmir" and "izmir" both match. */
export function fold(text: string): string {
  return text
    .toLocaleLowerCase("tr")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/ı/g, "i");
}

/** Cluster colours, the same validated order as the notebooks. */
export const CLUSTER_HEX: readonly string[] = ["#2b7bb9", "#d9480f", "#7b4fc9", "#3e8e3e"];

export function clusterColor(cluster: number | null): string {
  return cluster === null ? OTHER_HEX : (CLUSTER_HEX[cluster] ?? OTHER_HEX);
}
