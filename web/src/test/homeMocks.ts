import { http, HttpResponse } from "msw";
import type { CatalogOut, CountsOut, CurrentStateOut } from "../api/types";

export const defaultCounts: CountsOut = {
  due_now: 0,
  new_remaining_today: 0,
  learning: 0,
  reviews_today: 0,
  daily_target: 10,
  daily_met: false,
  streak_days: 0,
};
export const defaultCatalog: CatalogOut = { tracks: [] };
export const defaultGoalState: CurrentStateOut = {
  week_start: "2026-12-01",
  goal: null,
  reminder: false,
  suggested_target: 50,
  points_total: 0,
  streak: { current_weeks: 0, best_weeks: 0, active: false },
};

/** MSW handlers for everything Home fetches on mount (besides /api/me). */
export function homeHandlers(
  over: {
    counts?: Partial<CountsOut>;
    catalog?: CatalogOut;
    goal?: CurrentStateOut;
  } = {},
) {
  return [
    http.get("/api/review/counts", () =>
      HttpResponse.json({ ...defaultCounts, ...over.counts }),
    ),
    http.get("/api/catalog", () => HttpResponse.json(over.catalog ?? defaultCatalog)),
    http.get("/api/goals/current", () => HttpResponse.json(over.goal ?? defaultGoalState)),
  ];
}
