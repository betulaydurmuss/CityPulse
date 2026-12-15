import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Async, Card, Empty } from "../components/States";
import { useFormat, useLang } from "../i18n";
import {
  useAirQuality,
  useCity,
  useTrafficProfile,
  type AirQualityDay,
  type Indicator,
} from "../lib/api";
import { CITY_HEX, OTHER_HEX } from "../lib/cities";
import {
  addDays,
  boxStats,
  groupMean,
  month,
  percentile,
  weekday,
  type BoxStats,
} from "../lib/stats";
import { AXIS, GRID, TODAY, asText, legendText, monthTicks } from "../lib/chart";
import { usePilot } from "../lib/usePilot";

type Pollutant = "pm2_5" | "pm10" | "nitrogen_dioxide" | "ozone";
const POLLUTANTS: Pollutant[] = ["pm2_5", "pm10", "nitrogen_dioxide", "ozone"];
const BOX_POLLUTANTS = [
  "pm2_5",
  "pm10",
  "nitrogen_dioxide",
  "ozone",
  "sulphur_dioxide",
  "carbon_monoxide",
] as const;
const AMENITIES = [
  "hospital_per_100k",
  "university_per_100k",
  "school_per_100k",
  "museum_per_100k",
  "theatre_per_100k",
  "restaurant_per_100k",
  "cafe_per_100k",
  "park_per_100k",
  "green_m2_per_person",
  "transit_stops_per_km2",
];

function DailyChart({ plate, stations }: { plate: number; stations: boolean }) {
  const { t } = useTranslation();
  const format = useFormat();
  const [pollutant, setPollutant] = useState<Pollutant>("pm2_5");
  const start = addDays(TODAY, -365);
  const model = useAirQuality(plate, "model", start, TODAY);
  const station = useAirQuality(plate, "station", start, TODAY, stations);

  const rows = useMemo(() => {
    const measured = new Map((station.data ?? []).map((d) => [d.date, d[pollutant]]));
    return (model.data ?? []).map((d) => ({
      date: d.date,
      model: d[pollutant],
      station: measured.get(d.date) ?? null,
    }));
  }, [model.data, station.data, pollutant]);

  return (
    <>
      <div className="segmented" role="radiogroup" aria-label={t("analysis.pollutant")}>
        {POLLUTANTS.map((p) => (
          <button
            key={p}
            type="button"
            role="radio"
            aria-checked={pollutant === p}
            onClick={() => {
              setPollutant(p);
            }}
          >
            {t(`pollutants.${p}`)}
          </button>
        ))}
      </div>
      <Async query={model} height={300} isEmpty={(d) => d.length === 0}>
        {() => (
          <ResponsiveContainer width="100%" height={300}>
            <LineChart data={rows} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
              <CartesianGrid stroke={GRID} vertical={false} />
              <XAxis
                dataKey="date"
                tick={AXIS}
                ticks={monthTicks(
                  rows.map((r) => r.date),
                  2,
                )}
                tickFormatter={(d: string) => format.date(d, { month: "short", year: "2-digit" })}
              />
              <YAxis tick={AXIS} width={44} unit="" />
              <Tooltip
                labelFormatter={(d) =>
                  format.date(asText(d), { day: "numeric", month: "long", year: "numeric" })
                }
                formatter={(value) => `${format.number(Number(value), 1)} µg/m³`}
              />
              <Legend formatter={legendText} />
              <Line
                type="monotone"
                dataKey="model"
                name={t("analysis.model")}
                stroke={CITY_HEX[plate] ?? OTHER_HEX}
                strokeWidth={2}
                dot={false}
                isAnimationActive={false}
              />
              {stations && (
                <Line
                  type="monotone"
                  dataKey="station"
                  name={t("analysis.station")}
                  stroke="#1b2430"
                  strokeWidth={1.25}
                  dot={false}
                  connectNulls={false}
                  isAnimationActive={false}
                />
              )}
            </LineChart>
          </ResponsiveContainer>
        )}
      </Async>
    </>
  );
}

function BoxRow({ label, stats, unit }: { label: string; stats: BoxStats | null; unit: string }) {
  const format = useFormat();
  if (!stats) {
    return (
      <tr>
        <th scope="row">{label}</th>
        <td colSpan={2} className="muted">
          –
        </td>
      </tr>
    );
  }
  const span = stats.max - stats.min || 1;
  const x = (v: number) => 4 + ((v - stats.min) / span) * 192;
  return (
    <tr>
      <th scope="row">{label}</th>
      <td>
        <svg
          width="200"
          height="24"
          role="img"
          aria-label={`${label}: ${format.number(stats.median, 1)} ${unit}`}
        >
          <line
            x1={x(stats.min)}
            x2={x(stats.max)}
            y1={12}
            y2={12}
            stroke="#5b6673"
            strokeWidth={1}
          />
          <rect
            x={x(stats.q1)}
            y={5}
            width={Math.max(x(stats.q3) - x(stats.q1), 2)}
            height={14}
            rx={3}
            fill="#e6f2f1"
            stroke="#0f766e"
          />
          <line
            x1={x(stats.median)}
            x2={x(stats.median)}
            y1={4}
            y2={20}
            stroke="#0f766e"
            strokeWidth={2}
          />
        </svg>
      </td>
      <td className="cp-num small">
        {format.number(stats.min, 1)} · <strong>{format.number(stats.median, 1)}</strong> ·{" "}
        {format.number(stats.max, 1)}
      </td>
    </tr>
  );
}

function Distributions({ plate }: { plate: number }) {
  const { t } = useTranslation();
  const station = useAirQuality(plate, "station", "2023-01-01", TODAY);
  return (
    <Async query={station} height={220} isEmpty={(d) => d.length === 0}>
      {(data) => (
        <table className="table">
          <thead>
            <tr>
              <th scope="col">{t("analysis.pollutant")}</th>
              <th scope="col">
                <span className="visually-hidden">box</span>
              </th>
              <th scope="col">%2 · median · %98 (µg/m³)</th>
            </tr>
          </thead>
          <tbody>
            {BOX_POLLUTANTS.map((p) => (
              <BoxRow
                key={p}
                label={t(`pollutants.${p}`)}
                stats={boxStats(data.map((d) => d[p]))}
                unit="µg/m³"
              />
            ))}
          </tbody>
        </table>
      )}
    </Async>
  );
}

function Patterns({ plate }: { plate: number }) {
  const { t } = useTranslation();
  const format = useFormat();
  const all = useAirQuality(plate, "model", "2023-01-01", TODAY);
  const months = t("months", { returnObjects: true }) as string[];
  const days = t("weekdays", { returnObjects: true }) as string[];
  const color = CITY_HEX[plate] ?? OTHER_HEX;

  const seasonal = (data: AirQualityDay[]) =>
    groupMean(
      data,
      (d) => month(d.date),
      (d) => d.pm2_5,
      [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
    ).map((g) => ({ label: months[g.key - 1] ?? String(g.key), value: g.value }));
  const weekly = (data: AirQualityDay[]) =>
    groupMean(
      data,
      (d) => weekday(d.date),
      (d) => d.nitrogen_dioxide,
      [1, 2, 3, 4, 5, 6, 7],
    ).map((g) => ({ label: days[g.key - 1] ?? String(g.key), value: g.value }));

  const chart = (rows: { label: string; value: number | null }[], name: string) => (
    <ResponsiveContainer width="100%" height={220}>
      <BarChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="label" tick={AXIS} interval={0} />
        <YAxis tick={AXIS} width={36} />
        <Tooltip formatter={(v) => `${format.number(Number(v), 1)} µg/m³`} />
        <Bar
          dataKey="value"
          name={name}
          fill={color}
          radius={[4, 4, 0, 0]}
          isAnimationActive={false}
        />
      </BarChart>
    </ResponsiveContainer>
  );

  return (
    <Async query={all} height={220}>
      {(data) => (
        <div className="grid grid--two">
          <div>
            <h3 className="chart-title">
              {t("analysis.seasonTitle")} · {t("pollutants.pm2_5")}
            </h3>
            {chart(seasonal(data), t("pollutants.pm2_5"))}
          </div>
          <div>
            <h3 className="chart-title">
              {t("analysis.weekdayTitle")} · {t("pollutants.nitrogen_dioxide")}
            </h3>
            {chart(weekly(data), t("pollutants.nitrogen_dioxide"))}
          </div>
        </div>
      )}
    </Async>
  );
}

function Amenities({ indicators }: { indicators: Indicator[] }) {
  const { t } = useTranslation();
  const format = useFormat();
  const rows = AMENITIES.map((key) => indicators.find((i) => i.indicator === key)).filter(
    (i): i is Indicator => i !== undefined,
  );
  if (rows.length === 0) return <Empty />;
  return (
    <table className="table">
      <thead>
        <tr>
          <th scope="col">{t("compare.indicator")}</th>
          <th scope="col" className="num">
            {t("analysis.value")}
          </th>
          <th scope="col">{t("analysis.nationalPosition")}</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => {
          const pct = percentile(row.rank, row.of);
          return (
            <tr key={row.indicator}>
              <th scope="row">
                {t(`indicators.${row.indicator}`)} <span className="muted small">({row.year})</span>
              </th>
              <td className="cp-num num">{format.number(row.value, 1)}</td>
              <td>
                <div className="meter" aria-hidden="true">
                  <span style={{ width: `${String(pct)}%` }} />
                </div>
                <span className="small muted">{t("analysis.betterThan", { pct })}</span>
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function TrafficProfile({ plate }: { plate: number }) {
  const { t } = useTranslation();
  const format = useFormat();
  const profile = useTrafficProfile(plate, plate === 34);
  if (plate !== 34) return null;
  return (
    <Async query={profile} height={220} isEmpty={(d) => d.length === 0}>
      {(data) => {
        const rows = Array.from({ length: 24 }, (_, hour) => ({
          hour,
          weekday:
            data.find((d) => d.day_type === "weekday" && d.hour === hour)?.avg_speed_kmh ?? null,
          weekend:
            data.find((d) => d.day_type === "weekend" && d.hour === hour)?.avg_speed_kmh ?? null,
        }));
        return (
          <>
            <h3 className="chart-title">{t("analysis.profileTitle")}</h3>
            <ResponsiveContainer width="100%" height={220}>
              <LineChart data={rows} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
                <CartesianGrid stroke={GRID} vertical={false} />
                <XAxis dataKey="hour" tick={AXIS} />
                <YAxis tick={AXIS} width={36} />
                <Tooltip formatter={(v) => `${format.number(Number(v), 1)} km/h`} />
                <Legend formatter={legendText} />
                <Line
                  dataKey="weekday"
                  name={t("analysis.weekday")}
                  stroke="#2b7bb9"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  dataKey="weekend"
                  name={t("analysis.weekend")}
                  stroke="#d9480f"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </>
        );
      }}
    </Async>
  );
}

export function Analysis() {
  const { t } = useTranslation();
  const lang = useLang();
  const format = useFormat();
  const pilot = usePilot();
  const city = useCity(pilot.plate, lang);

  return (
    <div className="grid">
      <Card title={t("analysis.dailyTitle")} caption={t("analysis.dailyCaption")} id="daily">
        <DailyChart plate={pilot.plate} stations={pilot.isPilot} />
        {!pilot.isPilot && <p className="small muted">{t("analysis.pilotOnly")}</p>}
        <p className="small muted">{t("app.notAdvice")}</p>
      </Card>
      <div className="grid grid--two">
        <Card
          title={t("analysis.distributionTitle")}
          caption={t("analysis.distributionCaption")}
          id="dist"
        >
          {pilot.isPilot ? (
            <Distributions plate={pilot.plate} />
          ) : (
            <Empty>{t("analysis.pilotOnly")}</Empty>
          )}
        </Card>
        <Card title={t("analysis.trafficTitle")} id="traffic">
          <Async query={city} height={120}>
            {(data) =>
              data.traffic ? (
                <>
                  <dl className="facts facts--row">
                    <div>
                      <dt>{t("analysis.congestion")}</dt>
                      <dd className="cp-num">{format.percent(data.traffic.congestion_pct, 1)}</dd>
                    </div>
                    <div>
                      <dt>{t("analysis.travelTime")}</dt>
                      <dd className="cp-num">
                        {format.number((data.traffic.travel_time_10km_s ?? 0) / 60, 1)}{" "}
                        {t("analysis.minutes")}
                      </dd>
                    </div>
                    <div>
                      <dt>{t("analysis.rushSpeed")}</dt>
                      <dd className="cp-num">
                        {format.number(data.traffic.rush_hour_speed_kmh, 1)} km/h
                      </dd>
                    </div>
                  </dl>
                  <p className="small muted">
                    {data.traffic.source_url ? (
                      <a href={data.traffic.source_url} target="_blank" rel="noreferrer noopener">
                        {t("analysis.trafficSource")}
                      </a>
                    ) : (
                      t("analysis.trafficSource")
                    )}
                  </p>
                </>
              ) : (
                <Empty>{t("analysis.noTraffic")}</Empty>
              )
            }
          </Async>
          <TrafficProfile plate={pilot.plate} />
        </Card>
      </div>
      <Card
        title={`${t("analysis.seasonTitle")} / ${t("analysis.weekdayTitle")}`}
        caption={t("analysis.patternCaption")}
        id="patterns"
      >
        <Patterns plate={pilot.plate} />
      </Card>
      <Card
        title={t("analysis.amenitiesTitle")}
        caption={t("analysis.amenitiesCaption")}
        id="amenities"
      >
        <Async query={city} height={240}>
          {(data) => <Amenities indicators={data.indicators} />}
        </Async>
      </Card>
    </div>
  );
}
