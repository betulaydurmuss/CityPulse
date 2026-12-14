import { useTranslation } from "react-i18next";

import { Card, Empty } from "../components/States";

export function Report() {
  const { t } = useTranslation();
  return (
    <Card title={t("nav.report")} id="report">
      <Empty>{t("report.soon")}</Empty>
    </Card>
  );
}
