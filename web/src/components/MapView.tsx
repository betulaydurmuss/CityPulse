import "maplibre-gl/dist/maplibre-gl.css";

import { Map as MapLibreMap, NavigationControl, setWorkerUrl } from "maplibre-gl";
// Vite bundles MapLibre's worker with its imports and serves it from our own
// origin, so the CSP can keep worker-src to 'self'.
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { useEffect, useRef } from "react";

setWorkerUrl(workerUrl);

/** OpenFreeMap's Positron style: OpenStreetMap data, no API key. */
export const BASEMAP_STYLE = "https://tiles.openfreemap.org/styles/positron";

/**
 * A MapLibre map that calls ``onReady`` once its style has loaded. Layers are
 * added by the caller; ``onReady`` runs again only when the map is rebuilt.
 */
export function MapView({
  center,
  zoom,
  label,
  onReady,
  height = 480,
  basemap = true,
}: {
  center: [number, number];
  zoom: number;
  label: string;
  onReady: (map: MapLibreMap) => void;
  height?: number;
  basemap?: boolean;
}) {
  const container = useRef<HTMLDivElement>(null);
  const ready = useRef(onReady);
  useEffect(() => {
    ready.current = onReady;
  });

  useEffect(() => {
    if (!container.current) return;
    const map = new MapLibreMap({
      container: container.current,
      style: basemap
        ? BASEMAP_STYLE
        : {
            version: 8,
            sources: {},
            layers: [{ id: "bg", type: "background", paint: { "background-color": "#f5f7f8" } }],
          },
      center,
      zoom,
      attributionControl: { compact: true },
      cooperativeGestures: true,
    });
    map.addControl(new NavigationControl({ showCompass: false }), "top-right");
    map.on("load", () => {
      ready.current(map);
    });
    return () => {
      map.remove();
    };
    // The map is built once per mount; center and zoom are initial values.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [basemap]);

  return (
    <div ref={container} className="map" style={{ height }} role="region" aria-label={label} />
  );
}
