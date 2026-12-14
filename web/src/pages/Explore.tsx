import {
  Popup,
  type ExpressionSpecification,
  type GeoJSONSource,
  type Map as MapLibreMap,
} from "maplibre-gl";
import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { MapView } from "../components/MapView";
import { Async, Card } from "../components/States";
import { useFormat, useLang } from "../i18n";
import {
  useCity,
  useDistricts,
  usePois,
  type DistrictProperties,
  type FeatureCollectionOf,
  type PoiProperties,
} from "../lib/api";
import { usePilot } from "../lib/usePilot";

/** The six layers the plan names, each with its own colour and a label. */
const LAYERS = [
  { category: "university", color: "#2b7bb9" },
  { category: "hospital", color: "#d9480f" },
  { category: "park", color: "#3e8e3e" },
  { category: "restaurant", color: "#b7791f" },
  { category: "museum", color: "#7b4fc9" },
  { category: "historic", color: "#5b6673" },
] as const;
const EMPTY: FeatureCollectionOf<PoiProperties> = { type: "FeatureCollection", features: [] };
const LIST_LIMIT = 200;

function CityMap({
  center,
  pois,
  districts,
  label,
}: {
  center: [number, number];
  pois: FeatureCollectionOf<PoiProperties>;
  districts: FeatureCollectionOf<DistrictProperties> | undefined;
  label: string;
}) {
  const map = useRef<MapLibreMap | null>(null);
  const [ready, setReady] = useState(false);

  const onReady = (m: MapLibreMap) => {
    map.current = m;
    m.addSource("districts", {
      type: "geojson",
      data: { type: "FeatureCollection", features: [] },
    });
    m.addLayer({
      id: "district-line",
      type: "line",
      source: "districts",
      paint: { "line-color": "#0f766e", "line-width": 1, "line-opacity": 0.6 },
    });
    m.addSource("pois", { type: "geojson", data: EMPTY });
    m.addLayer({
      id: "poi-dots",
      type: "circle",
      source: "pois",
      paint: {
        "circle-radius": ["interpolate", ["linear"], ["zoom"], 8, 2.5, 14, 6],
        "circle-color": [
          "match",
          ["get", "category"],
          ...LAYERS.flatMap((l) => [l.category, l.color]),
          "#8a94a0",
        ] as unknown as ExpressionSpecification,
        "circle-stroke-color": "#ffffff",
        "circle-stroke-width": 1,
      },
    });
    m.on("click", "poi-dots", (event) => {
      const feature = event.features?.[0];
      if (!feature || feature.geometry.type !== "Point") return;
      const name = (feature.properties["name"] as string | undefined) ?? "";
      if (!name) return;
      // Text content, never HTML: names come from OpenStreetMap.
      const content = document.createElement("strong");
      content.textContent = name;
      new Popup({ closeButton: false })
        .setLngLat(feature.geometry.coordinates as [number, number])
        .setDOMContent(content)
        .addTo(m);
    });
    m.on("mouseenter", "poi-dots", () => {
      m.getCanvas().style.cursor = "pointer";
    });
    m.on("mouseleave", "poi-dots", () => {
      m.getCanvas().style.cursor = "";
    });
    setReady(true);
  };

  useEffect(() => {
    if (!ready || !map.current) return;
    void map.current.getSource<GeoJSONSource>("pois")?.setData(pois);
  }, [pois, ready]);

  useEffect(() => {
    if (!ready || !map.current || !districts) return;
    void map.current.getSource<GeoJSONSource>("districts")?.setData(districts);
  }, [districts, ready]);

  return <MapView center={center} zoom={9.5} label={label} onReady={onReady} height={520} />;
}

export function Explore() {
  const { t } = useTranslation();
  const lang = useLang();
  const format = useFormat();
  const pilot = usePilot();
  const city = useCity(pilot.plate, lang);
  const districts = useDistricts(pilot.plate);
  const [active, setActive] = useState<string[]>(["museum", "historic", "university"]);
  const pois = usePois(pilot.plate, active);
  const [filter, setFilter] = useState("");

  const listed = useMemo(() => {
    const needle = filter.trim().toLocaleLowerCase(lang);
    const features = (pois.data?.features ?? []).filter((f) => f.properties.name);
    return needle
      ? features.filter((f) => f.properties.name?.toLocaleLowerCase(lang).includes(needle))
      : features;
  }, [pois.data, filter, lang]);

  const topDistricts = useMemo(
    () =>
      [...(districts.data?.features ?? [])]
        .sort((a, b) => b.properties.pois - a.properties.pois)
        .slice(0, 5),
    [districts.data],
  );

  return (
    <div className="grid grid--explore">
      <Card title={t("explore.about")} id="about">
        <Async query={city} height={160}>
          {(data) => (
            <>
              {data.text ? (
                <>
                  <p className="extract">{data.text.extract}</p>
                  <p className="small muted">
                    {t("explore.source")}:{" "}
                    <a href={data.text.url} target="_blank" rel="noreferrer noopener">
                      Wikipedia
                    </a>{" "}
                    ({data.text.licence})
                  </p>
                </>
              ) : null}
              <dl className="facts facts--row">
                <div>
                  <dt>{t("explore.population")}</dt>
                  <dd className="cp-num">
                    {format.number(data.population)}{" "}
                    <span className="muted small">({data.population_year})</span>
                  </dd>
                </div>
                <div>
                  <dt>{t("explore.area")}</dt>
                  <dd className="cp-num">{format.number(data.area_km2)} km²</dd>
                </div>
                <div>
                  <dt>{t("explore.density")}</dt>
                  <dd className="cp-num">{format.number(data.density)} / km²</dd>
                </div>
                <div>
                  <dt>{t("explore.districts")}</dt>
                  <dd className="cp-num">{districts.data?.features.length ?? "–"}</dd>
                </div>
              </dl>
            </>
          )}
        </Async>
      </Card>

      <Card title={t("explore.topDistricts")} id="districts">
        <Async query={districts} height={160}>
          {() => (
            <ol className="rank-list">
              {topDistricts.map((d) => (
                <li key={d.properties.name}>
                  <span>{d.properties.name}</span>
                  <span className="cp-num">
                    {format.number(d.properties.pois)} {t("explore.places")}
                  </span>
                </li>
              ))}
            </ol>
          )}
        </Async>
      </Card>

      <Card title={t("explore.layers")} id="layers" className="span-2">
        <fieldset className="layer-toggles">
          <legend className="visually-hidden">{t("explore.layers")}</legend>
          {LAYERS.map((layer) => (
            <label key={layer.category} className="layer-toggle">
              <input
                type="checkbox"
                checked={active.includes(layer.category)}
                onChange={(e) => {
                  setActive((current) =>
                    e.target.checked
                      ? [...current, layer.category]
                      : current.filter((c) => c !== layer.category),
                  );
                }}
              />
              <span
                className="layer-toggle__dot"
                style={{ background: layer.color }}
                aria-hidden="true"
              />
              {t(`categories.${layer.category}`)}
            </label>
          ))}
        </fieldset>
        <Async query={city} height={520}>
          {(data) => (
            <CityMap
              center={[data.lon, data.lat]}
              pois={pois.data ?? EMPTY}
              districts={districts.data}
              label={t("explore.mapLabel", { city: pilot.name })}
            />
          )}
        </Async>
      </Card>

      <Card title={t("explore.list")} id="places" className="span-2">
        <label className="search__label" htmlFor="poi-filter">
          {t("explore.filter")}
        </label>
        <input
          id="poi-filter"
          className="input"
          type="search"
          value={filter}
          onChange={(e) => {
            setFilter(e.target.value);
          }}
        />
        <p className="small muted" aria-live="polite">
          {t("explore.shown", {
            shown: Math.min(listed.length, LIST_LIMIT),
            total: listed.length,
          })}
        </p>
        <ul className="poi-list">
          {listed.slice(0, LIST_LIMIT).map((f) => (
            <li key={f.properties.id}>
              <span
                className="layer-toggle__dot"
                style={{
                  background: LAYERS.find((l) => l.category === f.properties.category)?.color,
                }}
                aria-hidden="true"
              />
              <span>
                {(lang === "en" ? f.properties.name_en : null) ?? f.properties.name}
                <span className="muted small">
                  {" "}
                  · {t(`categories.${f.properties.category}`)}
                  {f.properties.district ? ` · ${f.properties.district}` : ""}
                </span>
              </span>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
