import { Download } from "lucide-react";
import { useTranslation } from "react-i18next";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Async, Card } from "../components/States";
import { useFormat, useLang } from "../i18n";
import { reportPdfUrl, useReport, type CityReport } from "../lib/api";
import { AXIS, GRID, asText, legendText } from "../lib/chart";
import { CITY_HEX, OTHER_HEX } from "../lib/cities";
import { aqiBand } from "../lib/stats";
import { usePilot } from "../lib/usePilot";

function Paragraphs({ report, id }: { report: CityReport; id: string }) {
  const section = report.sections.find((s) => s.id === id);
  if (!section) return null;
  return (
    <div className="report-text">
      {section.paragraphs.map((p) => (
        <p key={p}>{p}</p>
      ))}
    </div>
  );
}

function Summary({ report }: { report: CityReport }) {
  const { t } = useTranslation();
  const format = useFormat();
  const lang = useLang();
  const band = report.aqi ? aqiBand(report.aqi.value) : null;
  const start = report.data_period.start;
  const end = report.data_period.end;
  return (
    <section className="cp-card span-2 report-summary" aria-labelledby="report-title">
      <div className="report-summary__head">
        <div>
          <h2 className="card-title" id="report-title">
            {report.title}
          </h2>
          <p className="card-caption">{t("report.lead")}</p>
        </div>
        <a
          className="cp-button"
          href={reportPdfUrl(report.plate, lang)}
          download={`citypulse-${String(report.plate)}-${lang}.pdf`}
        >
          <Download size={16} aria-hidden="true" />
          {t("report.download")}
        </a>
      </div>
      <dl className="report-summary__facts">
        <div className="report-summary__score">
          <dt>{t("report.overall")}</dt>
          <dd>
            <span className="cp-num report-summary__big">{format.number(report.overall, 0)}</span>
            <span className="muted"> / 100</span>
          </dd>
          <dd className="small muted">
            {t("report.rank", { rank: report.overall_rank, of: report.overall_of })}
          </dd>
        </div>
        <div>
          <dt>{t("report.cluster")}</dt>
          <dd>{report.cluster ?? "–"}</dd>
          <dt>{t("report.similar")}</dt>
          <dd>{report.similar.join(", ") || "–"}</dd>
        </div>
        <div>
          <dt>{t("report.aqi")}</dt>
          <dd>
            {report.aqi && band ? (
              <>
                <span className="cp-num">{format.number(report.aqi.value, 0)}</span>{" "}
                <span className={`cp-aq cp-aq--${band}`}>{t(`aq.${band}`)}</span>
                <span className="small muted"> · {format.date(report.aqi.date)}</span>
              </>
            ) : (
              "–"
            )}
          </dd>
        </div>
      </dl>
      <Paragraphs report={report} id="summary" />
      {start && end && (
        <p className="small muted">
          {t("report.generated", {
            date: format.date(report.generated_at.slice(0, 10), {
              day: "numeric",
              month: "long",
              year: "numeric",
            }),
            start: format.date(start, { month: "long", year: "numeric" }),
            end: format.date(end, { day: "numeric", month: "long", year: "numeric" }),
          })}
        </p>
      )}
    </section>
  );
}

function Profile({ report, color }: { report: CityReport; color: string }) {
  const { t } = useTranslation();
  const format = useFormat();
  const rows = report.dimensions.map((d) => ({ label: d.label, score: Math.round(d.score) }));
  return (
    <Card
      title={t("report.profileTitle")}
      caption={t("report.profileCaption")}
      id="report-profile"
      className="span-2"
    >
      <div className="report-profile">
        <ResponsiveContainer width="100%" height={300}>
          <RadarChart data={rows} outerRadius="72%">
            <PolarGrid stroke={GRID} />
            <PolarAngleAxis dataKey="label" tick={{ fontSize: 12, fill: "#1b2430" }} />
            <PolarRadiusAxis domain={[0, 100]} tick={false} axisLine={false} tickCount={5} />
            <Radar
              name={report.name}
              dataKey="score"
              stroke={color}
              fill={color}
              fillOpacity={0.2}
              strokeWidth={2}
              isAnimationActive={false}
            />
            <Tooltip formatter={(v) => [format.number(Number(v), 0), t("report.score")]} />
          </RadarChart>
        </ResponsiveContainer>
        <table className="table">
          <thead>
            <tr>
              <th scope="col">{t("report.dimension")}</th>
              <th scope="col" className="num">
                {t("report.score")}
              </th>
              <th scope="col" className="num">
                {t("report.position")}
              </th>
            </tr>
          </thead>
          <tbody>
            {report.dimensions.map((d) => (
              <tr key={d.key}>
                <th scope="row">{d.label}</th>
                <td className="cp-num num">{format.number(d.score, 0)}</td>
                <td className="cp-num num">
                  {d.rank} / {d.of}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Paragraphs report={report} id="profile" />
    </Card>
  );
}

function Strengths({ report }: { report: CityReport }) {
  const { t } = useTranslation();
  const rows = [
    ...report.strengths.map((s) => ({ ...s, kind: "strength" as const })),
    ...report.weaknesses.map((s) => ({ ...s, kind: "weakness" as const })),
  ];
  return (
    <Card title={t("report.strengthsTitle")} id="report-strengths">
      <ul className="report-points">
        {rows.map((r) => (
          <li key={`${r.kind}-${r.key}`} className={`report-points__item is-${r.kind}`}>
            <span className="report-points__tag">{t(`report.${r.kind}`)}</span>
            <span className="report-points__label">{r.label}</span>
            <span className="cp-num">{r.value}</span>
            <span className="small muted">
              {t("report.average")} ({r.scope}): <span className="cp-num">{r.mean}</span>
            </span>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function ForecastSection({ report, color }: { report: CityReport; color: string }) {
  const { t } = useTranslation();
  const format = useFormat();
  const forecast = report.forecast;
  const rows = forecast
    ? [
        ...forecast.past.map((d) => ({
          date: d.date,
          actual: d.pm2_5,
          value: null as number | null,
          band: null as [number, number] | null,
        })),
        ...forecast.points.map((p) => ({
          date: p.target_date,
          actual: null as number | null,
          value: p.value,
          band: p.low !== null && p.high !== null ? ([p.low, p.high] as [number, number]) : null,
        })),
      ]
    : [];
  return (
    <Card title={t("report.forecastTitle")} id="report-forecast" className="span-2">
      <Paragraphs report={report} id="forecast" />
      {forecast && (
        <ResponsiveContainer width="100%" height={260}>
          <ComposedChart data={rows} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis
              dataKey="date"
              tick={AXIS}
              tickFormatter={(d: string) => format.date(d)}
              minTickGap={32}
            />
            <YAxis tick={AXIS} width={40} />
            <Tooltip
              labelFormatter={(d) => format.date(asText(d), { day: "numeric", month: "long" })}
              formatter={(value, name) =>
                Array.isArray(value)
                  ? [
                      `${format.number(Number(value[0]), 1)}–${format.number(Number(value[1]), 1)} µg/m³`,
                      name,
                    ]
                  : [`${format.number(Number(value), 1)} µg/m³`, name]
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
      )}
    </Card>
  );
}

function Sources({ report }: { report: CityReport }) {
  const { t } = useTranslation();
  return (
    <Card title={t("report.sourcesTitle")} id="report-sources" className="span-2">
      <Paragraphs report={report} id="sources" />
      <table className="table">
        <thead>
          <tr>
            <th scope="col">{t("report.indicator")}</th>
            <th scope="col">{t("report.source")}</th>
            <th scope="col" className="num">
              {t("report.year")}
            </th>
          </tr>
        </thead>
        <tbody>
          {report.sources.map((s) => (
            <tr key={s.indicator}>
              <th scope="row">{s.label}</th>
              <td>{s.source}</td>
              <td className="cp-num num">{s.year}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

export function Report() {
  const pilot = usePilot();
  const lang = useLang();
  const { t } = useTranslation();
  const report = useReport(pilot.plate, lang);
  const color = CITY_HEX[pilot.plate] ?? OTHER_HEX;
  return (
    <Async query={report} height={480}>
      {(data) => (
        <div className="grid grid--explore">
          <Summary report={data} />
          <Profile report={data} color={color} />
          <Strengths report={data} />
          <Card title={t("report.environmentTitle")} id="report-environment">
            <Paragraphs report={data} id="environment" />
          </Card>
          <ForecastSection report={data} color={color} />
          <Sources report={data} />
        </div>
      )}
    </Async>
  );
}
