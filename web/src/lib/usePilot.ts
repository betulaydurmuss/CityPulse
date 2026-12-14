import { useOutletContext } from "react-router";

import type { Pilot } from "./cities";

/** The pilot city of the current /city/:slug page, set by CityLayout. */
export function usePilot(): Pilot {
  return useOutletContext<Pilot>();
}
