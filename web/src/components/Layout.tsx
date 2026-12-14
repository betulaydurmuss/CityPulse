import logo from "@brand/logo/logo-light.svg";
import { useTranslation } from "react-i18next";
import { Link, NavLink, Outlet } from "react-router";

import { useLang } from "../i18n";

export function Layout() {
  const { t, i18n } = useTranslation();
  const lang = useLang();

  return (
    <div className="shell">
      <a className="skip-link" href="#main">
        {t("app.skip")}
      </a>
      <header className="shell__header">
        <Link to="/" className="shell__brand">
          <img src={logo} alt="CityPulse" height={32} />
        </Link>
        <nav className="shell__nav" aria-label="CityPulse">
          <NavLink to="/" end>
            {t("nav.home")}
          </NavLink>
          <NavLink to="/compare">{t("nav.compare")}</NavLink>
        </nav>
        <div className="lang-switch" role="group" aria-label={t("app.language")}>
          {(["tr", "en"] as const).map((code) => (
            <button
              key={code}
              type="button"
              aria-pressed={lang === code}
              onClick={() => {
                void i18n.changeLanguage(code);
              }}
            >
              {code.toUpperCase()}
            </button>
          ))}
        </div>
      </header>
      <main id="main" className="shell__main" tabIndex={-1}>
        <Outlet />
      </main>
      <footer className="shell__footer">
        <p>{t("app.notAdvice")}</p>
        <p>{t("app.footer")}</p>
      </footer>
    </div>
  );
}
