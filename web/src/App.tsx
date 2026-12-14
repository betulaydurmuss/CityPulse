import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { createBrowserRouter, Link, RouterProvider } from "react-router";

import { Layout } from "./components/Layout";
import { Empty } from "./components/States";
import { Analysis } from "./pages/Analysis";
import { Anomalies } from "./pages/Anomalies";
import { CityLayout } from "./pages/CityLayout";
import { Compare } from "./pages/Compare";
import { Explore } from "./pages/Explore";
import { Forecast } from "./pages/Forecast";
import { Home } from "./pages/Home";
import { Report } from "./pages/Report";

function NotFound() {
  const { t } = useTranslation();
  return (
    <section className="cp-card">
      <h1>{t("state.notFound")}</h1>
      <Empty />
      <Link to="/" className="cp-button cp-button--secondary">
        {t("state.backHome")}
      </Link>
    </section>
  );
}

const router = createBrowserRouter([
  {
    element: <Layout />,
    children: [
      { index: true, element: <Home /> },
      { path: "compare", element: <Compare /> },
      {
        path: "city/:slug",
        element: <CityLayout />,
        children: [
          { index: true, element: <Explore /> },
          { path: "analysis", element: <Analysis /> },
          { path: "anomalies", element: <Anomalies /> },
          { path: "forecast", element: <Forecast /> },
          { path: "report", element: <Report /> },
        ],
      },
      { path: "*", element: <NotFound /> },
    ],
  },
]);

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  );
}
