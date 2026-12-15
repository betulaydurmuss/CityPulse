import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { useFormat } from "../i18n";
import { DIMENSIONS, type ProvinceScore } from "../lib/api";
import { CITY_HEX, cityByPlate, pilotByPlate, PILOTS } from "../lib/cities";
import { EQUAL_WEIGHTS, rankProvinces, type Weights } from "../lib/ranking";

/** Decision support: weight the five dimensions and rank the 81 provinces. */
export function Ranking({ rows }: { rows: ProvinceScore[] }) {
  const { t } = useTranslation();
  const format = useFormat();
  const [weights, setWeights] = useState<Weights>(EQUAL_WEIGHTS);
  const ranked = useMemo(() => rankProvinces(rows, weights), [rows, weights]);
  const pilots = PILOTS.map((p) => ranked.find((r) => r.plate === p.plate)).filter(
    (r): r is NonNullable<typeof r> => r !== undefined,
  );
  pilots.sort((x, y) => x.rank - y.rank);

  return (
    <div className="ranking">
      <fieldset className="ranking__weights">
        <legend className="visually-hidden">{t("report.rankingTitle")}</legend>
        {DIMENSIONS.map((d) => (
          <label key={d} className="ranking__weight">
            <span>{t(`dimensions.${d}`)}</span>
            <input
              type="range"
              min={0}
              max={100}
              step={5}
              value={weights[d]}
              aria-label={t("report.weight", { dimension: t(`dimensions.${d}`) })}
              onChange={(e) => {
                setWeights({ ...weights, [d]: Number(e.target.value) });
              }}
            />
            <span className="cp-num ranking__value">{weights[d]}</span>
          </label>
        ))}
        <button
          type="button"
          className="cp-button cp-button--secondary"
          onClick={() => {
            setWeights(EQUAL_WEIGHTS);
          }}
        >
          {t("report.resetWeights")}
        </button>
      </fieldset>
      <div className="grid grid--two">
        <div>
          <h3 className="chart-title">{t("report.top")}</h3>
          <ol className="ranking__list">
            {ranked.slice(0, 10).map((r) => (
              <RankRow
                key={r.plate}
                plate={r.plate}
                name={r.name}
                rank={r.rank}
                score={format.number(r.score, 0)}
              />
            ))}
          </ol>
        </div>
        <div>
          <h3 className="chart-title">{t("report.pilots")}</h3>
          <ol className="ranking__list">
            {pilots.map((r) => (
              <RankRow
                key={r.plate}
                plate={r.plate}
                name={r.name}
                rank={r.rank}
                score={format.number(r.score, 0)}
              />
            ))}
          </ol>
        </div>
      </div>
    </div>
  );
}

function RankRow({
  plate,
  name,
  rank,
  score,
}: {
  plate: number;
  name: string;
  rank: number;
  score: string;
}) {
  const { t } = useTranslation();
  const pilot = pilotByPlate(plate);
  const city = cityByPlate(plate);
  return (
    <li className="ranking__row">
      <span className="cp-num ranking__rank">{t("report.place", { rank })}</span>
      <span className="ranking__name">
        {pilot && (
          <span className="swatch" style={{ background: CITY_HEX[plate] }} aria-hidden="true" />
        )}
        {city ? <Link to={`/city/${city.slug}/report`}>{name}</Link> : name}
      </span>
      <span className="cp-num">{score}</span>
    </li>
  );
}
