import i18n from "i18next";
import { initReactI18next, useTranslation } from "react-i18next";

import type { Lang } from "./lib/api";
import { en } from "./locales/en";
import { tr } from "./locales/tr";

const STORAGE_KEY = "citypulse.lang";

function initialLanguage(): Lang {
  const stored = window.localStorage.getItem(STORAGE_KEY);
  if (stored === "tr" || stored === "en") return stored;
  return navigator.language.toLowerCase().startsWith("tr") ? "tr" : "en";
}

void i18n.use(initReactI18next).init({
  resources: { tr: { translation: tr }, en: { translation: en } },
  lng: initialLanguage(),
  fallbackLng: "tr",
  interpolation: { escapeValue: false },
  returnObjects: true,
});

i18n.on("languageChanged", (lang) => {
  window.localStorage.setItem(STORAGE_KEY, lang);
  document.documentElement.lang = lang;
});
document.documentElement.lang = i18n.language;

export function useLang(): Lang {
  const { i18n: instance } = useTranslation();
  return instance.language === "en" ? "en" : "tr";
}

/** Number formatting in the active language: 15.754.053 or 15,754,053. */
export function useFormat() {
  const lang = useLang();
  const locale = lang === "tr" ? "tr-TR" : "en-GB";
  return {
    lang,
    number: (value: number | null | undefined, digits = 0) =>
      value === null || value === undefined
        ? "–"
        : value.toLocaleString(locale, {
            minimumFractionDigits: digits,
            maximumFractionDigits: digits,
          }),
    /** 55.8 → "%55,8" in Turkish, "55.8%" in English. */
    percent: (value: number | null | undefined, digits = 0) => {
      if (value === null || value === undefined) return "–";
      const text = value.toLocaleString(locale, {
        minimumFractionDigits: digits,
        maximumFractionDigits: digits,
      });
      return lang === "tr" ? `%${text}` : `${text}%`;
    },
    date: (iso: string, options: Intl.DateTimeFormatOptions = { day: "numeric", month: "short" }) =>
      new Date(`${iso}T00:00:00Z`).toLocaleDateString(locale, { ...options, timeZone: "UTC" }),
  };
}

export default i18n;
