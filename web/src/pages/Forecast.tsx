import { useState } from "react";
import { useTranslation } from "react-i18next";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Async, Card } from "../components/States";
import { useFormat } from "../i18n";
import {
  useAirQuality,
  useBacktest,
  useForecast,
  useModelRun,
  type Forecast as ForecastData,
  type ModelRun,
  type Target,
} from "../lib/api";
import { CITY_HEX, OTHER_HEX } from "../lib/cities";
import { addDays, aqiBand } from "../lib/stats";
import { AXIS, GRID, asText, legendText, monthTicks } from "../lib/chart";
import { usePilot } from "../lib/usePilot";

const METHODS = ["persistence", "seasonal_naive", "linear", "ridge", "random_forest"] as const;
const UNITS: Record<Target, string> = { pm2_5: "µg/m³", european_aqi: "" };

function ForecastChart({
  plate,
  forecast,
  target,
}: {
  plate: number;
  forecast: ForecastData;
  target: Target;
}) {
  const { t } = useTranslation();
  const format = useFormat();
  const history = useAirQuality(
    plate,
    "model",
    addDays(forecast.origin_date, -13),
    forecast.origin_date,
  );
  const color = CITY_HEX[plate] ?? OTHER_HEX;
  const unit = UNITS[target];

  const rows = [
    ...(history.data ?? []).map((d) => ({
      date: d.date,
      actual: d[target],
      value: null as number | null,
      band: null as [number, number] | null,
    })),
    ...forecast.points.map((p) => ({
      date: p.target_date,
      actual: null as number | null,
      value: p.value,
      band: p.low !== null && p.high !== null ? ([p.low, p.high] as [number, number]) : null,
    })),
  ];

  return (
    <>
      <ResponsiveContainer width="100%" height={320}>
        <ComposedChart data={rows} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
          <CartesianGrid stroke={GRID} vertical={false} />
          <XAxis
            dataKey="date"
            tick={AXIS}
            tickFormatter={(d: string) => format.date(d)}
            minTickGap={24}
          />
          <YAxis tick={AXIS} width={44} />
          <Tooltip
            labelFormatter={(d) =>
              format.date(asText(d), { weekday: "short", day: "numeric", month: "long" })
            }
            formatter={(value, name) =>
              Array.isArray(value)
                ? [
                    `${format.number(Number(value[0]), 1)}–${format.number(Number(value[1]), 1)} ${unit}`,
                    name,
                  ]
                : [`${format.number(Number(value), 1)} ${unit}`, name]
            }
          />
          <Legend formatter={legendText} />
          <Area
            dataKey="band"
            name={t("forecast.band")}
            fill={color}
            fillOpacity={0.18}
            stroke="none"
            isAnimationActive={false}
            connectNulls={false}
          />
          <Line
            dataKey="actual"
            name={t("forecast.actual")}
            stroke="#1b2430"
            strokeWidth={1.5}
            dot={false}
            isAnimationActive={false}
          />
          <Line
            dataKey="value"
            name={t("forecast.value")}
            stroke={color}
            strokeWidth={2.5}
            dot={{ r: 3 }}
            isAnimationActive={false}
          />
        </ComposedChart>
      </ResponsiveContainer>
      <ol className="forecast-days">
        {forecast.points.map((p) => {
          const band = target === "european_aqi" ? aqiBand(p.value) : null;
          return (
            <li key={p.horizon}>
              <span className="small muted">
                {format.date(p.target_date, { weekday: "short", day: "numeric" })}
              </span>
              <span className="cp-num forecast-days__value">
                {format.number(p.value, target === "pm2_5" ? 1 : 0)}
              </span>
              {band && <span className={`cp-aq cp-aq--${band}`}>{t(`aq.${band}`)}</span>}
              <span className="small muted cp-num">
                {format.number(p.low, 0)}–{format.number(p.high, 0)}
              </span>
            </li>
          );
        })}
      </ol>
    </>
  );
}

function Performance({ run, target }: { run: ModelRun; target: Target }) {
  const { t } = useTranslation();
  const format = useFormat();
  const rows = run.summary.filter((r) => r["target"] === target);
  const day1 = METHODS.map((m) => rows.find((r) => r["method"] === m && r["horizon"] === 1));
  const byHorizon = [1, 2, 3, 4, 5, 6, 7].map((h) => {
    const at = (m: string) =>
      rows.find((r) => r["method"] === m && r["horizon"] === h)?.["mae"] ?? null;
    return {
      horizon: h,
      random_forest: at("random_forest"),
      ridge: at("ridge"),
      persistence: at("persistence"),
    };
  });

  return (
    <div className="grid grid--two">
      <table className="table">
        <thead>
          <tr>
            <th scope="col">{t("forecast.method")}</th>
            <th scope="col" className="num">
              MAE
            </th>
            <th scope="col" className="num">
              RMSE
            </th>
            <th scope="col" className="num">
              R²
            </th>
          </tr>
        </thead>
        <tbody>
          {day1.map((r, i) =>
            r ? (
              <tr
                key={METHODS[i]}
                className={r["method"] === "random_forest" ? "is-highlight" : ""}
              >
                <th scope="row">{t(`methods.${String(r["method"])}`)}</th>
                <td className="cp-num num">{format.number(Number(r["mae"]), 2)}</td>
                <td className="cp-num num">{format.number(Number(r["rmse"]), 2)}</td>
                <td className="cp-num num">{format.number(Number(r["r2"]), 2)}</td>
              </tr>
            ) : null,
          )}
        </tbody>
      </table>
      <div>
        <h3 className="chart-title">{t("forecast.horizonTitle")}</h3>
        <ResponsiveContainer width="100%" height={220}>
          <LineChart data={byHorizon} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis dataKey="horizon" tick={AXIS} />
            <YAxis tick={AXIS} width={36} />
            <Tooltip
              formatter={(v) => format.number(Number(v), 2)}
              labelFormatter={(h) => `${asText(h)} ${t("forecast.daysAhead")}`}
            />
            <Legend formatter={legendText} />
            <Line
              dataKey="random_forest"
              name={t("methods.random_forest")}
              stroke="#0f766e"
              strokeWidth={2.5}
              isAnimationActive={false}
            />
            <Line
              dataKey="ridge"
              name={t("methods.ridge")}
              stroke="#d9480f"
              strokeWidth={1.5}
              isAnimationActive={false}
            />
            <Line
              dataKey="persistence"
              name={t("methods.persistence")}
              stroke="#8a94a0"
              strokeWidth={1.5}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

function Backtest({ plate, target }: { plate: number; target: Target }) {
  const { t } = useTranslation();
  const format = useFormat();
  const backtest = useBacktest(plate, target, 1);
  return (
    <Async query={backtest} height={280} isEmpty={(d) => d.length === 0}>
      {(rows) => (
        <ResponsiveContainer width="100%" height={280}>
          <LineChart data={rows} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis
              dataKey="target_date"
              tick={AXIS}
              ticks={monthTicks(rows.map((r) => r.target_date))}
              tickFormatter={(d: string) => format.date(d, { month: "short" })}
            />
            <YAxis tick={AXIS} width={44} />
            <Tooltip
              labelFormatter={(d) => format.date(asText(d), { day: "numeric", month: "long" })}
              formatter={(v) => format.number(Number(v), 1)}
            />
            <Legend formatter={legendText} />
            <Line
              dataKey="actual"
              name={t("forecast.actual")}
              stroke="#1b2430"
              strokeWidth={1.25}
              dot={false}
              isAnimationActive={false}
            />
            <Line
              dataKey="random_forest"
              name={t("methods.random_forest")}
              stroke={CITY_HEX[plate] ?? OTHER_HEX}
              strokeWidth={2}
              dot={false}
              isAnimationActive={false}
            />
            <Line
              dataKey="persistence"
              name={t("methods.persistence")}
              stroke="#8a94a0"
              strokeWidth={1.25}
              strokeDasharray="4 3"
              dot={false}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      )}
    </Async>
  );
}

export function Forecast() {
  const { t } = useTranslation();
  const format = useFormat();
  const pilot = usePilot();
  const [target, setTarget] = useState<Target>("pm2_5");
  const forecast = useForecast(pilot.plate, target);
  const run = useModelRun("forecasting");

  return (
    <div className="grid">
      <Card title={t("forecast.title")} id="forecast">
        <div className="segmented" role="radiogroup" aria-label={t("analysis.pollutant")}>
          {(["pm2_5", "european_aqi"] as const).map((v) => (
            <button
              key={v}
              type="button"
              role="radio"
              aria-checked={target === v}
              onClick={() => {
                setTarget(v);
              }}
            >
              {t(`pollutants.${v}`)}
            </button>
          ))}
        </div>
        <Async query={forecast} height={320}>
          {(data) => (
            <>
              <p className="small muted">
                {data.kind === "live"
                  ? t("forecast.live", {
                      date: format.date(data.origin_date, { day: "numeric", month: "long" }),
                    })
                  : t("forecast.backtest", {
                      date: format.date(data.origin_date, { day: "numeric", month: "long" }),
                    })}
              </p>
              <ForecastChart plate={pilot.plate} forecast={data} target={target} />
            </>
          )}
        </Async>
        <p className="small muted">{t("app.notAdvice")}</p>
      </Card>
      <Card
        title={t("forecast.performanceTitle")}
        caption={t("forecast.performanceCaption")}
        id="performance"
      >
        <Async query={run} height={220}>
          {(data) => <Performance run={data} target={target} />}
        </Async>
      </Card>
      <Card
        title={t("forecast.backtestTitle")}
        caption={t("forecast.backtestCaption", { city: pilot.name })}
        id="backtest"
      >
        <Backtest plate={pilot.plate} target={target} />
      </Card>
    </div>
  );
}
