import type { Map as MapLibreMap } from "maplibre-gl";
import { Search } from "lucide-react";
import { useMemo, useState, type CSSProperties } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router";

import { MapView } from "../components/MapView";
import { Async, Card } from "../components/States";
import { useFormat } from "../i18n";
import {
  useAirQuality,
  useCities,
  useProvinces,
  type City,
  type FeatureCollectionOf,
  type ProvinceProperties,
} from "../lib/api";
import {
  CITY_HEX,
  CLUSTER_HEX,
  PILOTS,
  cityByPlate,
  fold,
  pilotByPlate,
  type Pilot,
} from "../lib/cities";
import { TODAY } from "../lib/chart";
import { addDays, aqiBand } from "../lib/stats";

function clusterLabel(
  city: { cluster_label_en: string | null; cluster_label_tr: string | null },
  lang: string,
) {
  return (lang === "en" ? city.cluster_label_en : city.cluster_label_tr) ?? "–";
}

function ProvinceSearch({ cities }: { cities: City[] }) {
  const { t } = useTranslation();
  const [query, setQuery] = useState("");
  const matches = useMemo(() => {
    const needle = fold(query.trim());
    if (!needle) return [];
    return cities.filter((c) => fold(c.name).includes(needle)).slice(0, 8);
  }, [cities, query]);

  return (
    <div className="search">
      <label htmlFor="province-search" className="search__label">
        {t("home.search")}
      </label>
      <div className="search__field">
        <Search size={18} aria-hidden="true" />
        <input
          id="province-search"
          type="search"
          value={query}
          placeholder={t("home.searchPlaceholder")}
          autoComplete="off"
          onChange={(e) => {
            setQuery(e.target.value);
          }}
          aria-describedby="province-search-results"
        />
      </div>
      <ul id="province-search-results" className="search__results" aria-live="polite">
        {query.trim() && matches.length === 0 && <li className="muted">{t("home.noMatch")}</li>}
        {matches.map((city) => {
          const target = cityByPlate(city.plate);
          return (
            <li key={city.plate}>
              <Link to={target ? `/city/${target.slug}` : `/compare?a=${String(city.plate)}`}>
                <span>{city.name}</span>
                <span className="muted">{target ? t("home.open") : t("home.compareLink")}</span>
              </Link>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function TurkeyMap({
  provinces,
  cities,
}: {
  provinces: FeatureCollectionOf<ProvinceProperties>;
  cities: City[];
}) {
  const { t } = useTranslation();
  const navigate = useNavigate();

  const onReady = (map: MapLibreMap) => {
    map.addSource("provinces", { type: "geojson", data: provinces });
    map.addLayer({
      id: "province-fill",
      type: "fill",
      source: "provinces",
      paint: {
        "fill-color": [
          "match",
          ["coalesce", ["get", "cluster"], -1],
          0,
          CLUSTER_HEX[0] ?? "#888",
          1,
          CLUSTER_HEX[1] ?? "#888",
          2,
          CLUSTER_HEX[2] ?? "#888",
          3,
          CLUSTER_HEX[3] ?? "#888",
          "#8a94a0",
        ],
        "fill-opacity": 0.28,
      },
    });
    map.addLayer({
      id: "province-line",
      type: "line",
      source: "provinces",
      paint: { "line-color": "#ffffff", "line-width": 1 },
    });
    const pilots = {
      type: "FeatureCollection" as const,
      features: cities
        .filter((c) => c.is_pilot)
        .map((c) => ({
          type: "Feature" as const,
          geometry: { type: "Point" as const, coordinates: [c.lon, c.lat] },
          properties: { plate: c.plate, name: c.name, color: CITY_HEX[c.plate] ?? "#888" },
        })),
    };
    map.addSource("pilots", { type: "geojson", data: pilots });
    map.addLayer({
      id: "pilot-dots",
      type: "circle",
      source: "pilots",
      paint: {
        "circle-radius": 8,
        "circle-color": ["get", "color"],
        "circle-stroke-color": "#ffffff",
        "circle-stroke-width": 2,
      },
    });
    map.addLayer({
      id: "pilot-labels",
      type: "symbol",
      source: "pilots",
      layout: {
        "text-field": ["get", "name"],
        "text-offset": [0, 1.3],
        "text-anchor": "top",
        "text-size": 13,
        "text-font": ["Noto Sans Bold"],
      },
      paint: { "text-color": "#1b2430", "text-halo-color": "#ffffff", "text-halo-width": 1.5 },
    });
    map.on("click", "pilot-dots", (event) => {
      const plate = event.features?.[0]?.properties["plate"] as number | undefined;
      const pilot = plate === undefined ? undefined : pilotByPlate(plate);
      if (pilot) void navigate(`/city/${pilot.slug}`);
    });
    map.on("click", "province-fill", (event) => {
      const plate = event.features?.[0]?.properties["plate"] as number | undefined;
      const target = plate === undefined ? undefined : cityByPlate(plate);
      // A pilot dot sits on top of its province; let the dot's handler win.
      if (target && !target.isPilot) void navigate(`/city/${target.slug}`);
    });
    map.on("mouseenter", "province-fill", () => {
      map.getCanvas().style.cursor = "pointer";
    });
    map.on("mouseleave", "province-fill", () => {
      map.getCanvas().style.cursor = "";
    });
    map.on("mouseenter", "pilot-dots", () => {
      map.getCanvas().style.cursor = "pointer";
    });
    map.on("mouseleave", "pilot-dots", () => {
      map.getCanvas().style.cursor = "";
    });
  };

  return (
    <MapView
      center={[35.2, 39.0]}
      zoom={4.6}
      label={t("home.mapTitle")}
      onReady={onReady}
      height={440}
    />
  );
}

function PilotCard({ pilot, city }: { pilot: Pilot; city: City | undefined }) {
  const { t } = useTranslation();
  const format = useFormat();
  const air = useAirQuality(pilot.plate, "model", addDays(TODAY, -30), TODAY);
  const latest = air.data?.findLast((d) => d.european_aqi !== null);
  const band = latest?.european_aqi == null ? null : aqiBand(latest.european_aqi);

  return (
    <article
      className="cp-card pilot-card"
      style={{ "--cp-swatch": `var(${pilot.colorVar})` } as CSSProperties}
    >
      <h3>
        <span className="cp-legend__swatch" aria-hidden="true" /> {pilot.name}
      </h3>
      <dl className="facts">
        <div>
          <dt>{t("home.population")}</dt>
          <dd className="cp-num">{format.number(city?.population)}</dd>
        </div>
        <div>
          <dt>{t("home.currentAqi")}</dt>
          <dd>
            {latest?.european_aqi != null && band ? (
              <span className={`cp-aq cp-aq--${band}`}>
                <span className="cp-num">{format.number(latest.european_aqi)}</span>{" "}
                {t(`aq.${band}`)}
              </span>
            ) : (
              "–"
            )}
            {latest && <span className="muted small"> {format.date(latest.date)}</span>}
          </dd>
        </div>
        <div>
          <dt>{t("home.cluster")}</dt>
          <dd>{city ? clusterLabel(city, format.lang) : "–"}</dd>
        </div>
      </dl>
      <Link className="cp-button cp-button--secondary" to={`/city/${pilot.slug}`}>
        {t("home.open")}
      </Link>
    </article>
  );
}

export function Home() {
  const { t } = useTranslation();
  const cities = useCities();
  const provinces = useProvinces();

  return (
    <>
      <section className="hero">
        <p className="cp-card__eyebrow">{t("app.tagline")}</p>
        <h1>{t("home.title")}</h1>
        <p>{t("home.lead")}</p>
        <Async query={cities} height={48}>
          {(data) => <ProvinceSearch cities={data} />}
        </Async>
      </section>

      <Card title={t("home.mapTitle")} caption={t("home.mapCaption")} id="map-title">
        <Async query={provinces} height={440}>
          {(geo) => (
            <Async query={cities} height={440}>
              {(data) => <TurkeyMap provinces={geo} cities={data} />}
            </Async>
          )}
        </Async>
      </Card>

      <section aria-labelledby="pilots-title">
        <h2 id="pilots-title">{t("home.pilotsTitle")}</h2>
        <div className="pilot-grid">
          {PILOTS.map((pilot) => (
            <PilotCard
              key={pilot.slug}
              pilot={pilot}
              city={cities.data?.find((c) => c.plate === pilot.plate)}
            />
          ))}
        </div>
      </section>
    </>
  );
}
