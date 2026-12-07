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
          total_cards: 100,
          done_cards: 50,
          sections: [
            { id: "sec-1", order: 1, label: "Unit 1", title: "Education", due_count: 3, new_count: 17, total_cards: 40, done_cards: 40 },
            { id: "sec-2", order: 2, label: "Unit 2", title: "Health", due_count: 0, new_count: 0, total_cards: 60, done_cards: 10 },
          ],
        },
      ],
    },
    {
      track: "sentence",
      books: [
        {
          id: "book-2",
          slug: "sentences",
          title: "1000 Common Sentences",
          track: "sentence",
          grouping_label: "Part",
          order: 1,
          due_count: 0,
          new_count: 5,
          total_cards: 200,
          done_cards: 200,
          sections: [
            { id: "sec-s1", order: 1, label: "Part 1", title: "Greetings", due_count: 0, new_count: 5, total_cards: 200, done_cards: 200 },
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

test("daily goal progress shows x/y and streak", async () => {
  server.use(
    me,
    ...homeHandlers({
      counts: { reviews_today: 3, daily_target: 5, daily_met: false, streak_days: 3 },
    }),
  );
  renderRoute("/");
  expect(await screen.findByText(/3\/5 thẻ/)).toBeInTheDocument();
  expect(screen.getByText(/3 ngày liên tiếp/)).toBeInTheDocument();
});

test("daily goal met shows celebration, not a blocker", async () => {
  server.use(
    me,
    ...homeHandlers({
      counts: { due_now: 2, reviews_today: 12, daily_target: 10, daily_met: true, streak_days: 7 },
    }),
  );
  renderRoute("/");
  expect(await screen.findByText(/Đã đạt mục tiêu/)).toBeInTheDocument();
  // Queue still returns cards: review entry stays available.
  expect(screen.getByRole("link", { name: /Ôn 2 thẻ/ })).toBeInTheDocument();
});

test("renders book cards with cover, progress and links to /book/:slug", async () => {
  server.use(me, ...homeHandlers({ catalog }));
  renderRoute("/");
  const bookLink = await screen.findByRole("link", { name: /IELTS Vocabulary/ });
  expect(bookLink).toHaveAttribute("href", "/book/ielts-vocab");
  expect(screen.getByAltText(/IELTS Vocabulary/)).toHaveAttribute("src", "/covers/collocation.png");
  expect(screen.getByRole("progressbar", { name: /Tiến độ IELTS Vocabulary/ })).toHaveAttribute(
    "aria-valuenow",
    "50",
  );
  const sentenceLink = screen.getByRole("link", { name: /1000 Common Sentences/ });
  expect(sentenceLink).toHaveAttribute("href", "/book/sentences");
  expect(screen.getByAltText(/1000 Common Sentences/)).toHaveAttribute("src", "/covers/sentence.jpg");
  expect(screen.getByRole("progressbar", { name: /Tiến độ 1000 Common Sentences/ })).toHaveAttribute(
    "aria-valuenow",
    "100",
  );
});

test("renders exactly one 'Thẻ đã biết' link", async () => {
  server.use(me, ...homeHandlers({ catalog }));
  renderRoute("/");
  // Wait for BookCards to finish loading before counting, otherwise the
  // assertion races against the catalog fetch.
  await screen.findByRole("link", { name: /IELTS Vocabulary/ });
  const links = await screen.findAllByRole("link", { name: /Thẻ đã biết/ });
  expect(links).toHaveLength(1);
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

test("header title never crops on mobile viewport (wrap not truncate)", async () => {
  server.use(me, ...homeHandlers());
  renderRoute("/");
  const h1 = await screen.findByRole("heading", { name: "Trang chủ" });
  expect(h1.className).not.toMatch(/truncate/);
  const header = h1.closest("header");
  expect(header?.className).toMatch(/flex-wrap/);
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
