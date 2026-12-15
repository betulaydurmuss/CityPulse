import type { Map as MapLibreMap } from "maplibre-gl";
import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router";
import {
  CartesianGrid,
  Legend,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";

import { MapView } from "../components/MapView";
import { Ranking } from "../components/Ranking";
import { Async, Card } from "../components/States";
import { useFormat, useLang } from "../i18n";
import {
  useCities,
  useCity,
  useClusters,
  useLiveability,
  useProvinces,
  type CityDetail,
  type Clusters,
  type FeatureCollectionOf,
  type ProvinceProperties,
} from "../lib/api";
import { CLUSTER_HEX, cityByPlate, clusterColor } from "../lib/cities";
import { percentile } from "../lib/stats";
import { AXIS, GRID, legendText } from "../lib/chart";

const RADAR_INDICATORS = [
  "density",
  "good_aqi_day_share",
  "green_m2_per_person",
  "hospital_per_100k",
  "university_per_100k",
  "museum_per_100k",
  "restaurant_per_100k",
  "transit_stops_per_km2",
];
const PROFILE_INDICATORS = [
  "density",
  "pm2_5_mean",
  "good_aqi_day_share",
  "hospital_per_100k",
  "university_per_100k",
  "museum_per_100k",
  "restaurant_per_100k",
  "green_m2_per_person",
  "transit_stops_per_km2",
];
const PAIR_COLORS = ["#2b7bb9", "#d9480f"] as const;

type Format = ReturnType<typeof useFormat>;

/** Shares are stored as 0-1 and shown as percentages. */
function indicatorValue(format: Format, key: string, value: number | null): string {
  if (key.endsWith("_share")) return format.percent(value === null ? null : value * 100);
  return format.number(value, 1);
}

function clusterLabels(clusters: Clusters, lang: string): Map<number, string> {
  const labels = new Map<number, string>();
  for (const m of clusters.members) {
    if (!labels.has(m.cluster))
      labels.set(m.cluster, (lang === "en" ? m.label_en : m.label_tr) ?? "");
  }
  return labels;
}

function ClusterMap({ provinces }: { provinces: FeatureCollectionOf<ProvinceProperties> }) {
  const { t } = useTranslation();
  const onReady = (map: MapLibreMap) => {
    map.addSource("provinces", { type: "geojson", data: provinces });
    map.addLayer({
      id: "fill",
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
        "fill-opacity": 0.75,
      },
    });
    map.addLayer({
      id: "line",
      type: "line",
      source: "provinces",
      paint: { "line-color": "#ffffff", "line-width": 1 },
    });
  };
  return (
    <MapView
      center={[35.2, 39.0]}
      zoom={4.4}
      label={t("compare.mapTitle")}
      onReady={onReady}
      height={380}
      basemap={false}
    />
  );
}

function Pca({ clusters, highlight }: { clusters: Clusters; highlight: number[] }) {
  const { t } = useTranslation();
  const lang = useLang();
  const labels = clusterLabels(clusters, lang);
  const groups = [...labels.keys()].sort();
  return (
    <ResponsiveContainer width="100%" height={380}>
      <ScatterChart margin={{ top: 8, right: 16, bottom: 8, left: 0 }}>
        <CartesianGrid stroke={GRID} />
        <XAxis type="number" dataKey="pc1" name="PC1" tick={AXIS} />
        <YAxis type="number" dataKey="pc2" name="PC2" tick={AXIS} width={36} />
        <ZAxis type="number" dataKey="size" range={[40, 160]} />
        <Tooltip
          cursor={false}
          formatter={(v, name) => [typeof v === "number" ? v.toFixed(2) : String(v), name]}
          labelFormatter={() => ""}
          content={({ payload }) => {
            const p = payload[0]?.payload as { name?: string; cluster?: number } | undefined;
            return p?.name ? (
              <div className="tooltip">
                <strong>{p.name}</strong>
                <div className="small">{labels.get(p.cluster ?? -1)}</div>
              </div>
            ) : null;
          }}
        />
        <Legend formatter={legendText} />
        {groups.map((g) => (
          <Scatter
            key={g}
            name={`${t("compare.clusterN", { n: g + 1 })}: ${labels.get(g) ?? ""}`}
            data={clusters.members
              .filter((m) => m.cluster === g)
              .map((m) => ({ ...m, size: highlight.includes(m.plate) ? 4 : 1 }))}
            fill={clusterColor(g)}
            isAnimationActive={false}
            label={{
              dataKey: "name",
              position: "top",
              fontSize: 11,
              fill: "#1b2430",
              formatter: (v: unknown) =>
                typeof v === "string" &&
                clusters.members.some((m) => m.name === v && highlight.includes(m.plate))
                  ? v
                  : "",
            }}
          />
        ))}
      </ScatterChart>
    </ResponsiveContainer>
  );
}

function PairRadar({ a, b }: { a: CityDetail; b: CityDetail }) {
  const { t } = useTranslation();
  const rows = RADAR_INDICATORS.map((key) => {
    const ia = a.indicators.find((i) => i.indicator === key);
    const ib = b.indicators.find((i) => i.indicator === key);
    return {
      indicator: t(`indicators.${key}`),
      a: ia ? percentile(ia.rank, ia.of) : 0,
      b: ib ? percentile(ib.rank, ib.of) : 0,
    };
  });
  return (
    <ResponsiveContainer width="100%" height={380}>
      <RadarChart data={rows} outerRadius="70%">
        <PolarGrid stroke={GRID} />
        <PolarAngleAxis dataKey="indicator" tick={{ fontSize: 11, fill: "#5b6673" }} />
        <PolarRadiusAxis domain={[0, 100]} tick={{ fontSize: 10, fill: "#5b6673" }} angle={90} />
        <Radar
          name={a.name}
          dataKey="a"
          stroke={PAIR_COLORS[0]}
          fill={PAIR_COLORS[0]}
          fillOpacity={0.15}
          strokeWidth={2}
          isAnimationActive={false}
        />
        <Radar
          name={b.name}
          dataKey="b"
          stroke={PAIR_COLORS[1]}
          fill={PAIR_COLORS[1]}
          fillOpacity={0.15}
          strokeWidth={2}
          isAnimationActive={false}
        />
        <Legend formatter={legendText} />
        <Tooltip />
      </RadarChart>
    </ResponsiveContainer>
  );
}

function Similar({ city }: { city: CityDetail }) {
  const { t } = useTranslation();
  const format = useFormat();
  return (
    <div>
      <h3 className="chart-title">{t("compare.similarTitle", { city: city.name })}</h3>
      <ol className="rank-list">
        {city.similar.map((s) => {
          const target = cityByPlate(s.plate);
          return (
            <li key={s.plate}>
              {target ? <Link to={`/city/${target.slug}`}>{s.name}</Link> : <span>{s.name}</span>}
              <span className="cp-num muted small">
                {t("compare.distance")} {format.number(s.distance, 2)}
              </span>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

function SideBySide({ a, b }: { a: CityDetail; b: CityDetail }) {
  const { t } = useTranslation();
  const format = useFormat();
  const keys = PROFILE_INDICATORS;
  return (
    <table className="table">
      <thead>
        <tr>
          <th scope="col">{t("compare.indicator")}</th>
          <th scope="col" className="num">
            {a.name}
          </th>
          <th scope="col" className="num">
            {b.name}
          </th>
        </tr>
      </thead>
      <tbody>
        {keys.map((key) => {
          const ia = a.indicators.find((i) => i.indicator === key);
          const ib = b.indicators.find((i) => i.indicator === key);
          return (
            <tr key={key}>
              <th scope="row">
                {t(`indicators.${key}`)}{" "}
                <span className="muted small">({ia?.year ?? ib?.year})</span>
              </th>
              <td className="cp-num num">{indicatorValue(format, key, ia?.value ?? null)}</td>
              <td className="cp-num num">{indicatorValue(format, key, ib?.value ?? null)}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function Profiles({ clusters }: { clusters: Clusters }) {
  const { t } = useTranslation();
  const lang = useLang();
  const format = useFormat();
  const labels = clusterLabels(clusters, lang);
  const groups = [...labels.keys()].sort();
  const sizes = new Map<number, number>();
  for (const m of clusters.members) sizes.set(m.cluster, (sizes.get(m.cluster) ?? 0) + 1);
  return (
    <div className="table-scroll">
      <table className="table">
        <thead>
          <tr>
            <th scope="col">{t("compare.indicator")}</th>
            {groups.map((g) => (
              <th scope="col" key={g} className="num">
                <span
                  className="cp-legend__swatch"
                  style={{ background: clusterColor(g) }}
                  aria-hidden="true"
                />{" "}
                {t("compare.clusterN", { n: g + 1 })}
                <div className="small muted">{t("compare.members", { n: sizes.get(g) ?? 0 })}</div>
              </th>
            ))}
            <th scope="col" className="num">
              {t("compare.nationalMean")}
            </th>
          </tr>
        </thead>
        <tbody>
          {PROFILE_INDICATORS.map((key) => {
            const rows = clusters.profiles.filter((p) => p.indicator === key);
            return (
              <tr key={key}>
                <th scope="row">{t(`indicators.${key}`)}</th>
                {groups.map((g) => (
                  <td key={g} className="cp-num num">
                    {indicatorValue(format, key, rows.find((r) => r.cluster === g)?.mean ?? null)}
                  </td>
                ))}
                <td className="cp-num num muted">
                  {indicatorValue(format, key, rows[0]?.national_mean ?? null)}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <ul className="small muted cluster-labels">
        {groups.map((g) => (
          <li key={g}>
            {t("compare.clusterN", { n: g + 1 })}: {labels.get(g)}
          </li>
        ))}
      </ul>
    </div>
  );
}

function ProvinceSelect({
  id,
  label,
  value,
  onChange,
}: {
  id: string;
  label: string;
  value: number;
  onChange: (plate: number) => void;
}) {
  const cities = useCities();
  const sorted = useMemo(
    () => [...(cities.data ?? [])].sort((x, y) => x.name.localeCompare(y.name, "tr")),
    [cities.data],
  );
  return (
    <label className="select-field" htmlFor={id}>
      <span>{label}</span>
      <select
        id={id}
        value={value}
        onChange={(e) => {
          onChange(Number(e.target.value));
        }}
      >
        {sorted.map((c) => (
          <option key={c.plate} value={c.plate}>
            {c.name}
          </option>
        ))}
      </select>
    </label>
  );
}

function plateParam(value: string | null, fallback: number): number {
  const n = Number(value);
  return Number.isInteger(n) && n >= 1 && n <= 81 ? n : fallback;
}

export function Compare() {
  const { t } = useTranslation();
  const lang = useLang();
  const [params, setParams] = useSearchParams();
  const a = plateParam(params.get("a"), 34);
  const b = plateParam(params.get("b"), a === 6 ? 35 : 6);
  const clusters = useClusters();
  const liveability = useLiveability();
  const provinces = useProvinces();
  const cityA = useCity(a, lang);
  const cityB = useCity(b, lang);

  const set = (key: "a" | "b", plate: number) => {
    const next = new URLSearchParams(params);
    next.set(key, String(plate));
    setParams(next, { replace: true });
  };

  return (
    <div className="grid">
      <header>
        <h1>{t("compare.title")}</h1>
        <p className="lead">{t("compare.lead")}</p>
      </header>
      <div className="grid grid--two">
        <Card title={t("compare.mapTitle")} id="cluster-map">
          <Async query={provinces} height={380}>
            {(geo) => <ClusterMap provinces={geo} />}
          </Async>
          <Async query={clusters} height={40}>
            {(data) => (
              <div className="cp-legend">
                {[...clusterLabels(data, lang).entries()]
                  .sort(([x], [y]) => x - y)
                  .map(([g, label]) => (
                    <span key={g} className="cp-legend__item">
                      <span
                        className="cp-legend__swatch"
                        style={{ background: clusterColor(g) }}
                        aria-hidden="true"
                      />
                      {t("compare.clusterN", { n: g + 1 })}: {label}
                    </span>
                  ))}
              </div>
            )}
          </Async>
        </Card>
        <Card title={t("compare.pcaTitle")} caption={t("compare.pcaCaption")} id="pca">
          <Async query={clusters} height={380}>
            {(data) => <Pca clusters={data} highlight={[a, b]} />}
          </Async>
        </Card>
      </div>

      <Card title={t("report.rankingTitle")} caption={t("report.rankingCaption")} id="ranking">
        <Async query={liveability} height={320} isEmpty={(rows) => rows.length === 0}>
          {(rows) => <Ranking rows={rows} />}
        </Async>
      </Card>

      <Card title={t("compare.pickTitle")} id="pair">
        <div className="pair-selects">
          <ProvinceSelect
            id="first"
            label={t("compare.first")}
            value={a}
            onChange={(p) => {
              set("a", p);
            }}
          />
          <ProvinceSelect
            id="second"
            label={t("compare.second")}
            value={b}
            onChange={(p) => {
              set("b", p);
            }}
          />
        </div>
        <Async query={cityA} height={380}>
          {(dataA) => (
            <Async query={cityB} height={380}>
              {(dataB) => (
                <>
                  <div className="grid grid--two">
                    <div>
                      <h3 className="chart-title">{t("compare.radarTitle")}</h3>
                      <p className="small muted">{t("compare.radarCaption")}</p>
                      <PairRadar a={dataA} b={dataB} />
                    </div>
                    <SideBySide a={dataA} b={dataB} />
                  </div>
                  <div className="grid grid--two">
                    <Similar city={dataA} />
                    <Similar city={dataB} />
                  </div>
                </>
              )}
            </Async>
          )}
        </Async>
      </Card>

      <Card title={t("compare.profileTitle")} id="profiles">
        <Async query={clusters} height={240}>
          {(data) => <Profiles clusters={data} />}
        </Async>
      </Card>
    </div>
  );
}
