import type { UseQueryResult } from "@tanstack/react-query";
import { AlertTriangle, Inbox } from "lucide-react";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import type { ApiError } from "../lib/api";

export function Loading({ height = 240 }: { height?: number }) {
  const { t } = useTranslation();
  return (
    <div className="cp-skeleton" style={{ height }} aria-busy="true" role="status">
      <span className="visually-hidden">{t("state.loading")}</span>
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  const { t } = useTranslation();
  return (
    <div className="cp-state cp-state--error" role="alert">
      <AlertTriangle size={20} aria-hidden="true" />
      <span className="cp-state__title">{t("state.error")}</span>
      <span className="cp-num">{message}</span>
      {onRetry && (
        <button type="button" className="cp-button cp-button--secondary" onClick={onRetry}>
          {t("state.retry")}
        </button>
      )}
    </div>
  );
}

export function Empty({ children }: { children?: ReactNode }) {
  const { t } = useTranslation();
  return (
    <div className="cp-state">
      <Inbox size={20} aria-hidden="true" />
      <span>{children ?? t("state.empty")}</span>
    </div>
  );
}

/** Loading, error and empty states for one query; renders children with the data. */
export function Async<T>({
  query,
  children,
  height,
  isEmpty,
}: {
  query: UseQueryResult<T, ApiError>;
  children: (data: T) => ReactNode;
  height?: number;
  isEmpty?: (data: T) => boolean;
}) {
  if (query.isPending) return <Loading {...(height === undefined ? {} : { height })} />;
  if (query.isError) {
    return (
      <ErrorState
        message={query.error.message}
        onRetry={() => {
          void query.refetch();
        }}
      />
    );
  }
  if (isEmpty?.(query.data)) return <Empty />;
  return <>{children(query.data)}</>;
}

export function Card({
  title,
  caption,
  children,
  className = "",
  id,
}: {
  title: string;
  caption?: string;
  children: ReactNode;
  className?: string;
  id?: string;
}) {
  return (
    <section className={`cp-card ${className}`} aria-labelledby={id}>
      <h2 className="card-title" id={id}>
        {title}
      </h2>
      {caption && <p className="card-caption">{caption}</p>}
      {children}
    </section>
  );
}
