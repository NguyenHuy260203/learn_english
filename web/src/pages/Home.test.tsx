import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { server } from "../test/server";
import { renderRoute } from "../test/utils";
import { defaultGoalState, homeHandlers } from "../test/homeMocks";
import type { CatalogOut } from "../api/types";

const me = http.get("/api/me", () =>
  HttpResponse.json({ id: "u1", email: "a@b.co", pace: "standard", onboarded: true }),
);

const catalog: CatalogOut = {
  tracks: [
    {
      track: "collocation",
      books: [
        {
          id: "book-1",
          slug: "ielts-vocab",
          title: "IELTS Vocabulary",
          track: "collocation",
          grouping_label: "Unit",
          order: 1,
          due_count: 3,
          new_count: 20,
          sections: [
            { id: "sec-1", order: 1, label: "Unit 1", title: "Education", due_count: 3, new_count: 17 },
            { id: "sec-2", order: 2, label: "Unit 2", title: "Health", due_count: 0, new_count: 0 },
          ],
        },
      ],
    },
  ],
};

test("renders due-today count linking to /review", async () => {
  server.use(me, ...homeHandlers({ counts: { due_now: 7, new_remaining_today: 5, learning: 1 } }));
  renderRoute("/");
  const link = await screen.findByRole("link", { name: /Ôn 7 thẻ đến hạn hôm nay/ });
  expect(link).toHaveAttribute("href", "/review");
  expect(await screen.findByText(/5 thẻ mới hôm nay/)).toBeInTheDocument();
});

test("due_now = 0 shows calm empty state", async () => {
  server.use(me, ...homeHandlers());
  renderRoute("/");
  expect(await screen.findByText(/Không có thẻ nào đến hạn/)).toBeInTheDocument();
});

test("renders book, sections, badges and section links", async () => {
  server.use(me, ...homeHandlers({ catalog }));
  renderRoute("/");
  expect(await screen.findByText("IELTS Vocabulary")).toBeInTheDocument();
  const link = await screen.findByRole("link", { name: /Unit 1/ });
  expect(link).toHaveAttribute("href", "/review?book=ielts-vocab&section=sec-1");
  expect(link).toHaveAccessibleName(/đến hạn 3(\D|$)/);
  expect(link).toHaveAccessibleName(/mới 17(\D|$)/);
  const zero = screen.getByRole("link", { name: /Unit 2/ });
  expect(zero).toHaveAccessibleName(/đến hạn 0(\D|$)/);
  expect(zero).toHaveAccessibleName(/mới 0(\D|$)/);
});

test("grouping_label null never renders null/undefined", async () => {
  const c: CatalogOut = structuredClone(catalog);
  c.tracks[0].books[0].grouping_label = null;
  server.use(me, ...homeHandlers({ catalog: c }));
  const { container } = renderRoute("/");
  expect(await screen.findByText("IELTS Vocabulary")).toBeInTheDocument();
  expect(container.textContent).not.toMatch(/null|undefined/);
});

test("empty catalog shows empty state", async () => {
  server.use(me, ...homeHandlers({ catalog: { tracks: [] } }));
  renderRoute("/");
  expect(await screen.findByText(/Chưa có sách/)).toBeInTheDocument();
});

test("reminder banner shown when no goal links to goal creation", async () => {
  server.use(me, ...homeHandlers({ goal: { ...defaultGoalState, reminder: true } }));
  renderRoute("/");
  const link = await screen.findByRole("link", { name: /Đặt mục tiêu tuần/ });
  expect(link).toHaveAttribute("href", "/goal");
});

test("present goal shows progress, points and streak", async () => {
  server.use(
    me,
    ...homeHandlers({
      goal: {
        ...defaultGoalState,
        points_total: 1234,
        streak: { current_weeks: 2, best_weeks: 5, active: true },
        goal: {
          id: "g1",
          week_start: "2026-12-01",
          scope_type: "all",
          scope_ref: {},
          target_new_cards: 40,
          achieved_new_cards: 12,
          status: "active",
          completed_at: null,
        },
      },
    }),
  );
  renderRoute("/");
  expect(await screen.findByText("12/40")).toBeInTheDocument();
  expect(screen.getByText(/1234/)).toBeInTheDocument();
  expect(screen.getByText(/Chuỗi hiện tại: 2 tuần/)).toBeInTheDocument();
  expect(screen.getByText(/Tốt nhất: 5 tuần/)).toBeInTheDocument();
});

test("logout navigates to /login", async () => {
  server.use(me, ...homeHandlers(), http.post("/api/auth/logout", () => new HttpResponse(null, { status: 204 })));
  const { router } = renderRoute("/");
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: /Đăng xuất/ }));
  await waitFor(() => expect(router.state.location.pathname).toBe("/login"));
});

test("mid-session 401 on a protected fetch routes to /login", async () => {
  let meCalls = 0;
  server.use(
    http.get("/api/me", () => {
      meCalls += 1;
      if (meCalls === 1) {
        return HttpResponse.json({ id: "u1", email: "a@b.co", pace: "standard", onboarded: true });
      }
      return HttpResponse.json({ detail: "unauthorized" }, { status: 401 });
    }),
    http.get("/api/review/counts", () => HttpResponse.json({ detail: "x" }, { status: 401 })),
    http.get("/api/catalog", () => HttpResponse.json({ detail: "x" }, { status: 401 })),
    http.get("/api/goals/current", () => HttpResponse.json({ detail: "x" }, { status: 401 })),
  );
  const { router } = renderRoute("/");
  await waitFor(() => expect(router.state.location.pathname).toBe("/login"));
  expect(await screen.findByRole("heading", { name: "Đăng nhập" })).toBeInTheDocument();
});
