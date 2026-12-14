import { useEffect, useState } from "react";

export type ApiHealth =
  { state: "loading" } | { state: "ok" } | { state: "error"; message: string };

export function useApiHealth(): ApiHealth {
  const [health, setHealth] = useState<ApiHealth>({ state: "loading" });

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/health", { signal: controller.signal })
      .then((response) => {
        setHealth(
          response.ok
            ? { state: "ok" }
            : { state: "error", message: `HTTP ${String(response.status)}` },
        );
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setHealth({ state: "error", message: error instanceof Error ? error.message : "unknown" });
      });
    return () => {
      controller.abort();
    };
  }, []);

  return health;
}
