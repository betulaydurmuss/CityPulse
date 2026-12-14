import type { CSSProperties } from "react";
import { useTranslation } from "react-i18next";
import { Link, NavLink, Outlet, useParams } from "react-router";

import { Empty } from "../components/States";
import { pilotBySlug } from "../lib/cities";

const TABS = [
  { path: "", key: "explore" },
  { path: "analysis", key: "analysis" },
  { path: "anomalies", key: "anomalies" },
  { path: "forecast", key: "forecast" },
  { path: "report", key: "report" },
] as const;

export function CityLayout() {
  const { t } = useTranslation();
  const { slug } = useParams();
  const pilot = pilotBySlug(slug);

  if (!pilot) {
    return (
      <section className="cp-card">
        <h1>{t("state.notFound")}</h1>
        <Empty>{t("state.unknownCity")}</Empty>
        <Link to="/" className="cp-button cp-button--secondary">
          {t("state.backHome")}
        </Link>
      </section>
    );
  }

  return (
    <div className="city" style={{ "--cp-swatch": `var(${pilot.colorVar})` } as CSSProperties}>
      <header className="city__header">
        <h1>
          <span className="cp-legend__swatch city__swatch" aria-hidden="true" />
          {pilot.name}
        </h1>
        <nav className="tabs" aria-label={t("nav.cityTabs")}>
          {TABS.map((tab) => (
            <NavLink
              key={tab.key}
              to={tab.path ? `/city/${pilot.slug}/${tab.path}` : `/city/${pilot.slug}`}
              end
            >
              {t(`nav.${tab.key}`)}
            </NavLink>
          ))}
        </nav>
      </header>
      <Outlet context={pilot} />
    </div>
  );
}
