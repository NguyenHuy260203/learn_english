import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { server } from "../test/server";
import { renderRoute } from "../test/utils";
import type { SuspendedListOut } from "../api/types";

const me = http.get("/api/me", () =>
  HttpResponse.json({ id: "u1", email: "a@b.co", pace: "standard", onboarded: true }),
);

const suspended: SuspendedListOut = {
  items: [
    {
      card_id: "c-1",
      term: "set up",
      template: "term",
      book_slug: "ielts-vocab",
      book_title: "IELTS Vocabulary",
      section_label: "Unit 1",
      suspended_at: "2026-12-05T10:00:00Z",
    },
    {
      card_id: "c-2",
      term: "carry out",
      template: "example",
      book_slug: "ielts-vocab",
      book_title: "IELTS Vocabulary",
      section_label: "Unit 2",
      suspended_at: "2026-12-05T11:00:00Z",
    },
  ],
  total: 2,
  limit: 50,
  offset: 0,
};

function suspendedHandler(over: Partial<SuspendedListOut> = {}) {
  return http.get("/api/review/suspended", () =>
    HttpResponse.json({ ...suspended, ...over }),
  );
}

test("lists suspended cards with book and unit context", async () => {
  server.use(me, suspendedHandler());
  renderRoute("/suspended");
  expect(await screen.findByText("set up")).toBeInTheDocument();
  expect(screen.getByText("carry out")).toBeInTheDocument();
  expect(screen.getByText(/Unit 1/)).toBeInTheDocument();
});

test("unsuspend button calls POST /review/unsuspend and removes the card from the list", async () => {
  let body: unknown = null;
  const remaining = [...suspended.items];
  server.use(
    me,
    http.get("/api/review/suspended", () =>
      HttpResponse.json({ ...suspended, items: remaining, total: remaining.length }),
    ),
    http.post("/api/review/unsuspend", async ({ request }) => {
      body = await request.json();
      const { card_id } = body as { card_id: string };
      const idx = remaining.findIndex((i) => i.card_id === card_id);
      if (idx >= 0) remaining.splice(idx, 1);
      return HttpResponse.json({ ok: true });
    }),
  );
  renderRoute("/suspended");
  const user = userEvent.setup();
  const row = (await screen.findByText("set up")).closest("li") as HTMLElement;
  await user.click(within(row).getByRole("button", { name: /Học lại/ }));
  await waitFor(() =>
    expect(body).toEqual({ card_id: "c-1" }),
  );
  await waitFor(() => expect(screen.queryByText("set up")).not.toBeInTheDocument());
  expect(screen.getByText("carry out")).toBeInTheDocument();
});

test("empty list shows empty state", async () => {
  server.use(me, suspendedHandler({ items: [], total: 0 }));
  renderRoute("/suspended");
  expect(await screen.findByText(/Chưa có thẻ nào được đánh dấu/)).toBeInTheDocument();
});

test("fetch error shows an alert", async () => {
  server.use(
    me,
    http.get("/api/review/suspended", () =>
      HttpResponse.json({ detail: "boom" }, { status: 500 }),
    ),
  );
  renderRoute("/suspended");
  expect(await screen.findByRole("alert")).toBeInTheDocument();
});

test("Home links to /suspended", async () => {
  server.use(
    me,
    http.get("/api/review/counts", () =>
      HttpResponse.json({
        due_now: 0,
        new_remaining_today: 0,
        learning: 0,
        reviews_today: 0,
        daily_target: 10,
        daily_met: false,
        streak_days: 0,
      }),
    ),
    http.get("/api/catalog", () =>
      HttpResponse.json({
        tracks: [
          {
            track: "collocation",
            books: [
              {
                id: "b1",
                slug: "ielts-vocab",
                title: "IELTS Vocabulary",
                track: "collocation",
                grouping_label: "Unit",
                order: 1,
                due_count: 0,
                new_count: 0,
                total_cards: 0,
                done_cards: 0,
                sections: [],
              },
            ],
          },
        ],
      }),
    ),
    http.get("/api/goals/current", () =>
      HttpResponse.json({
        week_start: "2026-12-01",
        goal: null,
        reminder: false,
        suggested_target: 50,
        points_total: 0,
        streak: { current_weeks: 0, best_weeks: 0, active: false },
      }),
    ),
  );
  renderRoute("/");
  const link = await screen.findByRole("link", { name: /Thẻ đã biết/ });
  expect(link).toHaveAttribute("href", "/suspended");
});
