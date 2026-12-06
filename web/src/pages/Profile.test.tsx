import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { server } from "../test/server";
import { renderRoute } from "../test/utils";
import type { CurrentStateOut } from "../api/types";

const meHandler = (pace = "standard") =>
  http.get("/api/me", () => HttpResponse.json({ id: "u1", email: "a@b.co", pace, onboarded: true }));

const goalHandler = (over: Partial<CurrentStateOut> = {}) =>
  http.get("/api/goals/current", () =>
    HttpResponse.json({
      week_start: "2026-12-01",
      goal: null,
      reminder: false,
      suggested_target: 50,
      points_total: 1234,
      streak: { current_weeks: 2, best_weeks: 5, active: true },
      ...over,
    }),
  );

test("shows the user's pace, points and streak", async () => {
  server.use(meHandler("standard"), goalHandler());
  renderRoute("/profile");
  expect(await screen.findByText(/Nhịp hiện tại: Standard/)).toBeInTheDocument();
  expect(await screen.findByText(/1234/)).toBeInTheDocument();
  expect(screen.getByText(/Chuỗi hiện tại: 2 tuần/)).toBeInTheDocument();
  expect(screen.getByText(/Tốt nhất: 5 tuần/)).toBeInTheDocument();
});

test("changing pace to hardcore PATCHes /api/me/pace and reflects it", async () => {
  let posted: unknown = null;
  let pace = "standard";
  server.use(
    http.get("/api/me", () => HttpResponse.json({ id: "u1", email: "a@b.co", pace, onboarded: true })),
    goalHandler(),
    http.patch("/api/me/pace", async ({ request }) => {
      posted = await request.json();
      pace = "hardcore";
      return HttpResponse.json({ id: "u1", email: "a@b.co", pace, onboarded: true });
    }),
  );
  renderRoute("/profile");
  await screen.findByText(/Nhịp hiện tại: Standard/);
  await userEvent.click(screen.getByRole("button", { name: /Hardcore/ }));
  expect(posted).toEqual({ pace: "hardcore" });
  expect(await screen.findByText(/Nhịp hiện tại: Hardcore/)).toBeInTheDocument();
});

test("loading shows a placeholder", async () => {
  server.use(
    http.get("/api/me", () => new Promise(() => {})), // never resolves
    goalHandler(),
  );
  renderRoute("/profile");
  expect(await screen.findByText("Đang tải…")).toBeInTheDocument();
});

test("a goal-current error shows a message, not a white screen", async () => {
  server.use(
    meHandler("standard"),
    http.get("/api/goals/current", () => HttpResponse.json({ detail: "boom" }, { status: 500 })),
  );
  renderRoute("/profile");
  expect(await screen.findByText(/Không tải được thống kê/)).toBeInTheDocument();
});
