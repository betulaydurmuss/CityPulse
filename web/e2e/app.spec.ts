import { expect, test, type Page, type Route } from "@playwright/test";

import { en } from "../src/locales/en";
import { tr, type Strings } from "../src/locales/tr";
import { mockApi } from "./mockApi";

const PILOTS = [
  { slug: "istanbul", name: "İstanbul" },
  { slug: "ankara", name: "Ankara" },
  { slug: "izmir", name: "İzmir" },
  { slug: "bursa", name: "Bursa" },
  { slug: "antalya", name: "Antalya" },
  { slug: "eskisehir", name: "Eskişehir" },
] as const;

const LANGS = { tr, en } as const;

/** Headings each city tab must show once its data has loaded. */
const TABS: { path: string; headings: (s: Strings) => string[] }[] = [
  { path: "", headings: (s) => [s.explore.about, s.explore.layers, s.explore.list] },
  {
    path: "/analysis",
    headings: (s) => [
      s.analysis.dailyTitle,
      s.analysis.distributionTitle,
      s.analysis.amenitiesTitle,
    ],
  },
  {
    path: "/anomalies",
    headings: (s) => [s.anomalies.calendarTitle, s.anomalies.detailTitle, s.anomalies.methodsTitle],
  },
  {
    path: "/forecast",
    headings: (s) => [s.forecast.title, s.forecast.performanceTitle, s.forecast.backtestTitle],
  },
  {
    path: "/report",
    headings: (s) => [s.report.profileTitle, s.report.strengthsTitle, s.report.sourcesTitle],
  },
];

async function open(
  page: Page,
  lang: keyof typeof LANGS,
  path: string,
  overrides: Record<string, (route: Route) => unknown> = {},
) {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await mockApi(page, overrides);
  await page.addInitScript((l) => {
    localStorage.setItem("citypulse.lang", l);
  }, lang);
  await page.goto(path);
  return errors;
}

for (const [lang, s] of Object.entries(LANGS) as [keyof typeof LANGS, Strings][]) {
  test.describe(lang.toUpperCase(), () => {
    test("home lists the pilot cities and finds a province", async ({ page }) => {
      const errors = await open(page, lang, "/");
      await expect(page.getByRole("heading", { level: 1 })).toHaveText(s.home.title);
      for (const pilot of PILOTS) {
        await expect(page.getByRole("heading", { name: pilot.name, exact: true })).toBeVisible();
      }
      await page.getByLabel(s.home.search).fill("konya");
      await expect(
        page.getByRole("link", { name: new RegExp(`Konya.*${s.home.open}`) }),
      ).toBeVisible();
      await page.getByLabel(s.home.search).fill("zzz");
      await expect(page.getByText(s.home.noMatch)).toBeVisible();
      expect(errors).toEqual([]);
    });

    for (const pilot of PILOTS) {
      for (const tab of TABS) {
        test(`${pilot.slug}${tab.path || "/explore"}`, async ({ page }) => {
          const errors = await open(page, lang, `/city/${pilot.slug}${tab.path}`);
          await expect(page.getByRole("heading", { level: 1 })).toHaveText(pilot.name);
          for (const heading of tab.headings(s)) {
            await expect(page.getByRole("heading", { name: heading, exact: true })).toBeVisible();
          }
          await expect(page.locator(".cp-skeleton")).toHaveCount(0);
          await expect(page.getByRole("alert")).toHaveCount(0);
          expect(errors).toEqual([]);
        });
      }
    }

    test("compare shows the clusters and two cities side by side", async ({ page }) => {
      const errors = await open(page, lang, "/compare?a=34&b=26");
      await expect(page.getByRole("heading", { level: 1 })).toHaveText(s.compare.title);
      await expect(page.getByLabel(s.compare.first)).toHaveValue("34");
      await page.getByLabel(s.compare.second).selectOption("6");
      await expect(page).toHaveURL(/b=6/);
      await expect(
        page.getByRole("heading", { name: s.compare.similarTitle.replace("{{city}}", "Ankara") }),
      ).toBeVisible();
      expect(errors).toEqual([]);
    });
  });
}

test("a flagged day opens its details", async ({ page }) => {
  await open(page, "en", "/city/ankara/anomalies");
  await page.getByRole("button", { name: /10 December 2026/ }).click();
  await expect(page.getByText(en.anomalies.cause)).toBeVisible();
  await expect(page.getByText(en.causes["heating season"])).toBeVisible();
});

test("the language switch changes the interface", async ({ page }) => {
  await open(page, "tr", "/city/izmir/forecast");
  await expect(page.getByRole("heading", { name: tr.forecast.title })).toBeVisible();
  await page.getByRole("button", { name: "EN", exact: true }).click();
  await expect(page.getByRole("heading", { name: en.forecast.title })).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
});

test("a failed request shows an error with a retry", async ({ page }) => {
  let calls = 0;
  await open(page, "tr", "/city/istanbul/forecast", {
    "/api/cities/34/forecast": (route) => {
      calls += 1;
      return route.fulfill({ status: 500, json: { detail: "boom" } });
    },
  });
  const alert = page.getByRole("alert").first();
  await expect(alert).toContainText(tr.state.error);
  const before = calls;
  await alert.getByRole("button", { name: tr.state.retry }).click();
  await expect.poll(() => calls).toBeGreaterThan(before);
});

test("an empty series shows the empty state", async ({ page }) => {
  await open(page, "tr", "/city/bursa/anomalies", {
    "/api/cities/16/anomalies": (route) => route.fulfill({ json: [] }),
  });
  await expect(page.getByText(tr.anomalies.none)).toBeVisible();
});

test("an unknown city and an unknown page say so", async ({ page }) => {
  await open(page, "tr", "/city/atlantis");
  await expect(page.getByText(tr.state.unknownCity)).toBeVisible();
  await page.goto("/nowhere");
  await expect(page.getByRole("heading", { name: tr.state.notFound })).toBeVisible();
});

test("the report links its PDF in the current language", async ({ page }) => {
  await open(page, "en", "/city/eskisehir/report");
  const link = page.getByRole("link", { name: en.report.download });
  await expect(link).toHaveAttribute("href", "/api/cities/26/report.pdf?lang=en");
  await expect(page.getByText("Eskişehir summary en")).toBeVisible();
  await page.getByRole("button", { name: "TR", exact: true }).click();
  await expect(page.getByText("Eskişehir summary tr")).toBeVisible();
  await expect(page.getByRole("link", { name: tr.report.download })).toHaveAttribute(
    "href",
    "/api/cities/26/report.pdf?lang=tr",
  );
});

test("the ranking follows the weights", async ({ page }) => {
  await open(page, "en", "/compare");
  const card = page.getByRole("region", { name: en.report.rankingTitle });
  const first = card.locator(".ranking__list").first().locator(".ranking__name").first();
  const before = await first.textContent();
  for (const d of ["amenities", "transport", "social", "trend"] as const) {
    await card.getByLabel(en.report.weight.replace("{{dimension}}", en.dimensions[d])).fill("0");
  }
  await expect(first).not.toHaveText(before ?? "");
  await card.getByRole("button", { name: en.report.resetWeights }).click();
  await expect(first).toHaveText(before ?? "");
});

test("a province outside the pilots has its pages, with station data marked pilot-only", async ({
  page,
}) => {
  const errors = await open(page, "tr", "/city/konya");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Konya");
  await page.getByRole("link", { name: tr.nav.analysis }).click();
  await expect(page.getByText(tr.analysis.pilotOnly).first()).toBeVisible();
  await page.getByRole("link", { name: tr.nav.anomalies }).click();
  await expect(page.getByText(tr.anomalies.calendarCaptionModel)).toBeVisible();
  await page.getByRole("link", { name: tr.nav.forecast }).click();
  await page.getByRole("link", { name: tr.nav.report }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Konya");
  expect(errors).toEqual([]);
});
