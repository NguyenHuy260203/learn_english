import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { server } from "../test/server";
import { renderWithProviders } from "../test/utils";
import { defaultGoalState } from "../test/homeMocks";
import GoalCard from "./GoalCard";
import type { CurrentStateOut } from "../api/types";

function mount(goal: CurrentStateOut) {
  server.use(http.get("/api/goals/current", () => HttpResponse.json(goal)));
  return renderWithProviders(<GoalCard />);
}

test("reminder state renders an actionable link to /goal", async () => {
  mount({ ...defaultGoalState, goal: null, reminder: true });
  const link = await screen.findByRole("link", { name: /Đặt mục tiêu/ });
  expect(link).toHaveAttribute("href", "/goal");
});

test("existing-goal state renders an edit link to /goal", async () => {
  mount({
    ...defaultGoalState,
    reminder: false,
    goal: {
      id: "g1", week_start: "2026-12-01", scope_type: "book",
      scope_ref: { book_id: "b1" }, target_new_cards: 10,
      achieved_new_cards: 3, status: "active", completed_at: null,
    },
  });
  const link = await screen.findByRole("link", { name: /Sửa mục tiêu/ });
  expect(link).toHaveAttribute("href", "/goal");
});
