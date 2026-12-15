import { useMemo, useState, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";

import { Async, Card, Empty } from "../components/States";
import { useFormat } from "../i18n";
import { useAirQuality, useAnomalies, useModelRun, useWeather, type Anomaly } from "../lib/api";
import { addDays } from "../lib/stats";
import { usePilot } from "../lib/usePilot";

const METHODS = ["dbscan", "isolation_forest", "lof", "iqr", "zscore"] as const;
const CELL = 11;
const GAP = 2;

/** Days of one year laid out in week columns, Monday on top. */
function yearCells(year: number): { date: string; col: number; row: number }[] {
  const cells = [];
  const first = `${String(year)}-01-01`;
  const firstDay = new Date(`${first}T00:00:00Z`).getUTCDay();
  const offset = (firstDay + 6) % 7;
  for (let i = 0; ; i++) {
    const date = addDays(first, i);
    if (!date.startsWith(String(year))) break;
    const index = i + offset;
    cells.push({ date, col: Math.floor(index / 7), row: index % 7 });
  }
  return cells;
}

function Calendar({
  years,
  flagged,
  others,
  selected,
  onSelect,
}: {
  years: number[];
  flagged: Map<string, Anomaly>;
  others: Set<string>;
  selected: string | null;
  onSelect: (date: string) => void;
}) {
  const { t } = useTranslation();
  const format = useFormat();
  const months = t("months", { returnObjects: true }) as string[];

  return (
    <div className="calendar">
      {years.map((year) => {
        const cells = yearCells(year);
        const width = 54 * (CELL + GAP);
        return (
          <figure key={year} className="calendar__year">
            <figcaption className="cp-num">{year}</figcaption>
            <svg
              width={width}
              height={7 * (CELL + GAP) + 14}
              role="group"
              aria-label={String(year)}
              className="calendar__svg"
            >
              {months.map((m, i) => {
                const firstOfMonth = cells.find(
                  (c) => c.date === `${String(year)}-${String(i + 1).padStart(2, "0")}-01`,
                );
                return firstOfMonth ? (
                  <text
                    key={m}
                    x={firstOfMonth.col * (CELL + GAP)}
                    y={10}
                    className="calendar__month"
                  >
                    {m}
                  </text>
                ) : null;
              })}
              {cells.map((c) => {
                const anomaly = flagged.get(c.date);
                const state = anomaly ? "flagged" : others.has(c.date) ? "other" : "normal";
                const label = `${format.date(c.date, { day: "numeric", month: "long", year: "numeric" })}: ${
                  anomaly ? t("anomalies.flaggedDay") : t("anomalies.normalDay")
                }`;
                return (
                  <rect
                    key={c.date}
                    x={c.col * (CELL + GAP)}
                    y={14 + c.row * (CELL + GAP)}
                    width={CELL}
                    height={CELL}
                    rx={2}
                    className={`calendar__cell calendar__cell--${state}${selected === c.date ? " is-selected" : ""}`}
                    {...(anomaly
                      ? {
                          role: "button",
                          tabIndex: 0,
                          "aria-label": label,
                          "aria-pressed": selected === c.date,
                          onClick: () => {
                            onSelect(c.date);
                          },
                          onKeyDown: (e: KeyboardEvent) => {
                            if (e.key === "Enter" || e.key === " ") {
                              e.preventDefault();
                              onSelect(c.date);
                            }
                          },
                        }
                      : { "aria-hidden": true })}
                  >
                    <title>{label}</title>
                  </rect>
                );
              })}
            </svg>
          </figure>
        );
      })}
      <div className="cp-legend">
        <span className="cp-legend__item">
          <span className="calendar__key calendar__cell--flagged" aria-hidden="true" /> DBSCAN
        </span>
        <span className="cp-legend__item">
          <span className="calendar__key calendar__cell--other" aria-hidden="true" />
          {t("methods.isolation_forest")}, {t("methods.lof")}, {t("methods.iqr")},{" "}
          {t("methods.zscore")}
        </span>
      </div>
    </div>
  );
}

function causeText(cause: string | null, t: (key: string) => string): string {
  if (!cause) return "–";
  return cause
    .split(", ")
    .map((part) => t(`causes.${part}`))
    .join(", ");
}

function DayDetail({
  plate,
  anomaly,
  stations,
}: {
  plate: number;
  anomaly: Anomaly;
  stations: boolean;
}) {
  const { t } = useTranslation();
  const format = useFormat();
  const measured = useAirQuality(plate, stations ? "station" : "model", anomaly.date, anomaly.date);
  const modelled = useAirQuality(plate, "model", anomaly.date, anomaly.date);
  const weather = useWeather(plate, anomaly.date, anomaly.date);
  const pollutants = [
    "pm2_5",
    "pm10",
    "nitrogen_dioxide",
    "ozone",
    "sulphur_dioxide",
    "carbon_monoxide",
  ] as const;

  return (
    <div className="day-detail">
      <h3>
        {format.date(anomaly.date, {
          weekday: "long",
          day: "numeric",
          month: "long",
          year: "numeric",
        })}
      </h3>
      <dl className="facts facts--row">
        <div>
          <dt>{t("anomalies.cause")}</dt>
          <dd>{causeText(anomaly.cause, t)}</dd>
        </div>
        <div>
          <dt>{t("anomalies.score")}</dt>
          <dd className="cp-num">{format.number(anomaly.score, 2)}</dd>
        </div>
      </dl>
      <h4>{t(stations ? "anomalies.measured" : "anomalies.modelled")}</h4>
      <Async query={measured} height={60}>
        {(rows) => (
          <dl className="facts facts--row">
            {pollutants.map((p) => (
              <div key={p}>
                <dt>{t(`pollutants.${p}`)}</dt>
                <dd className="cp-num">{format.number(rows[0]?.[p] ?? null, 1)}</dd>
              </div>
            ))}
          </dl>
        )}
      </Async>
      <h4>{t("anomalies.weather")}</h4>
      <Async query={weather} height={60}>
        {(rows) => (
          <dl className="facts facts--row">
            <div>
              <dt>{t("anomalies.temperature")}</dt>
              <dd className="cp-num">{format.number(rows[0]?.temperature_mean ?? null, 1)} °C</dd>
            </div>
            <div>
              <dt>{t("anomalies.wind")}</dt>
              <dd className="cp-num">{format.number(rows[0]?.wind_speed_mean ?? null, 1)} km/h</dd>
            </div>
            <div>
              <dt>{t("anomalies.blh")}</dt>
              <dd className="cp-num">{format.number(rows[0]?.blh_mean ?? null)} m</dd>
            </div>
            <div>
              <dt>{t("anomalies.dust")}</dt>
              <dd className="cp-num">{format.number(modelled.data?.[0]?.dust ?? null, 1)} µg/m³</dd>
            </div>
          </dl>
        )}
      </Async>
    </div>
  );
}

function MethodTable({ plate, anomalies }: { plate: number; anomalies: Anomaly[] }) {
  const { t } = useTranslation();
  const format = useFormat();
  const run = useModelRun("anomaly");
  const counts = new Map<string, number>();
  for (const a of anomalies) counts.set(a.method, (counts.get(a.method) ?? 0) + 1);
  const overlap = (method: string) =>
    run.data?.summary.find(
      (r) => r["plate"] === plate && r["method_a"] === method && r["method_b"] === "dbscan",
    )?.["jaccard"];

  return (
    <table className="table">
      <thead>
        <tr>
          <th scope="col">{t("forecast.method")}</th>
          <th scope="col" className="num">
            {t("anomalies.dayCount")}
          </th>
          <th scope="col" className="num">
            {t("anomalies.overlap")}
          </th>
        </tr>
      </thead>
      <tbody>
        {METHODS.map((m) => {
          const count = counts.get(m) ?? 0;
          const jaccard = overlap(m);
          return (
            <tr key={m}>
              <th scope="row">{t(`methods.${m}`)}</th>
              <td className="cp-num num">{count}</td>
              <td className="cp-num num">
                {typeof jaccard === "number" ? format.number(jaccard, 2) : "–"}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

export function Anomalies() {
  const { t } = useTranslation();
  const pilot = usePilot();
  const anomalies = useAnomalies(pilot.plate);
  const [selected, setSelected] = useState<string | null>(null);

  const { flagged, others, years } = useMemo(() => {
    const rows = anomalies.data ?? [];
    const dbscan = new Map(rows.filter((a) => a.method === "dbscan").map((a) => [a.date, a]));
    const rest = new Set(rows.filter((a) => a.method !== "dbscan").map((a) => a.date));
    const allYears = [2023, 2024, 2025, 2026];
    const latest = rows.reduce((y, a) => Math.max(y, Number(a.date.slice(0, 4))), 2026);
    for (let y = 2027; y <= latest; y++) allYears.push(y);
    return { flagged: dbscan, others: rest, years: allYears };
  }, [anomalies.data]);

  const chosen = selected ? flagged.get(selected) : undefined;

  return (
    <div className="grid">
      <Card
        title={t("anomalies.calendarTitle")}
        caption={t(pilot.isPilot ? "anomalies.calendarCaption" : "anomalies.calendarCaptionModel")}
        id="calendar"
      >
        <Async query={anomalies} height={300}>
          {(rows) =>
            rows.length === 0 ? (
              <Empty>{t("anomalies.none")}</Empty>
            ) : (
              <Calendar
                years={years}
                flagged={flagged}
                others={others}
                selected={selected}
                onSelect={setSelected}
              />
            )
          }
        </Async>
      </Card>
      <div className="grid grid--two">
        <Card title={t("anomalies.detailTitle")} id="detail">
          {chosen ? (
            <DayDetail plate={pilot.plate} anomaly={chosen} stations={pilot.isPilot} />
          ) : (
            <Empty>{t("anomalies.pickDay")}</Empty>
          )}
        </Card>
        <Card
          title={t("anomalies.methodsTitle")}
          caption={t("anomalies.methodsCaption")}
          id="methods"
        >
          <Async query={anomalies} height={200}>
            {(rows) => <MethodTable plate={pilot.plate} anomalies={rows} />}
          </Async>
        </Card>
      </div>
    </div>
  );
}
