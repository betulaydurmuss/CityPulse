import logo from "@brand/logo/logo-light.svg";
import type { CSSProperties } from "react";

import { useApiHealth } from "./useApiHealth";

const PILOT_CITIES = [
  { code: "34", name: "İstanbul" },
  { code: "06", name: "Ankara" },
  { code: "35", name: "İzmir" },
  { code: "16", name: "Bursa" },
  { code: "07", name: "Antalya" },
  { code: "26", name: "Eskişehir" },
] as const;

export function App() {
  const health = useApiHealth();

  return (
    <div className="shell">
      <header className="shell__header">
        <img src={logo} alt="CityPulse" height={36} />
      </header>

      <main className="shell__main">
        <section className="hero">
          <h1>Şehrin nabzı, veriyle.</h1>
          <p>
            Türkiye şehirlerini keşfet, analiz et, karşılaştır. İlk sürüm altı pilot şehirle
            başlıyor.
          </p>
          <ul className="hero__cities">
            {PILOT_CITIES.map((city) => (
              <li
                key={city.code}
                style={{ "--cp-swatch": `var(--cp-city-${city.code})` } as CSSProperties}
              >
                <span className="cp-legend__swatch" aria-hidden="true" />
                {city.name}
              </li>
            ))}
          </ul>
        </section>

        <section className="cp-card status" aria-live="polite">
          <p className="cp-card__eyebrow">Sistem durumu</p>
          {health.state === "loading" && (
            <div className="cp-skeleton status__skeleton" aria-busy="true" />
          )}
          {health.state === "ok" && <span className="cp-aq cp-aq--good">API çalışıyor</span>}
          {health.state === "error" && (
            <div className="cp-state cp-state--error" role="alert">
              <span className="cp-state__title">API'ye ulaşılamıyor</span>
              <span className="cp-num">{health.message}</span>
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
