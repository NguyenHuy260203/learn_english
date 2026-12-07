import { render, screen, waitFor } from "@testing-library/react";
import { QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { createQueryClient } from "../api/queryClient";
import Review from "./Review";
import userEvent from "@testing-library/user-event";
import { delay, http, HttpResponse } from "msw";
import { server } from "../test/server";
import { renderRoute } from "../test/utils";
import type { QueueCard, QueueOut } from "../api/types";

const me = http.get("/api/me", () =>
  HttpResponse.json({ id: "u1", email: "a@b.co", pace: "standard", onboarded: true }),
);

const mk = (id: string, term: string): QueueCard => ({
  card_id: id,
  item_id: `i-${id}`,
  track: "collocation",
  template: "term_def",
  kind: "collocation",
  term,
  is_new: false,
  due: null,
  payload: { sources: [], definition_vi: `nghia ${term}`, example: "", example_source: "", notes: "", cloze_match: true },
});

const queue = (cards: QueueCard[], due_count = cards.length): QueueOut => ({
  cards,
  due_count,
  new_remaining: 0,
});

const two = queue([mk("c1", "alpha"), mk("c2", "beta")]);

async function gradeGood(user: ReturnType<typeof userEvent.setup>) {
  await user.click(await screen.findByRole("button", { name: "Hiện đáp án" }));
  await user.click(await screen.findByRole("button", { name: /Good/ }));
}

test("loads the queue and shows the first card with progress 1/N", async () => {
  server.use(me, http.get("/api/review/queue", () => HttpResponse.json(two)));
  renderRoute("/review");
  expect(await screen.findByText("alpha")).toBeInTheDocument();
  expect(screen.getByText("1/2")).toBeInTheDocument();
});

test("grading advances to the next card and posts the grade", async () => {
  let body: unknown = null;
  server.use(
    me,
    http.get("/api/review/queue", () => HttpResponse.json(two)),
    http.post("/api/review/grade", async ({ request }) => {
      body = await request.json();
      return HttpResponse.json({ card_id: "c1", due: "2026-12-06T00:00:00Z", state: 2, reps: 1, lapses: 0, is_new_introduced: false });
    }),
  );
  const user = userEvent.setup();
  renderRoute("/review");
  await gradeGood(user);
  expect(await screen.findByText("beta")).toBeInTheDocument();
  expect(screen.getByText("2/2")).toBeInTheDocument();
  await waitFor(() => expect(body).toMatchObject({ card_id: "c1", rating: 3 }));
});

test("grading the last card shows the done screen with a link home", async () => {
  server.use(
    me,
    http.get("/api/review/queue", () => HttpResponse.json(queue([mk("c1", "alpha")]))),
    http.post("/api/review/grade", () =>
      HttpResponse.json({ card_id: "c1", due: "2026-12-06T00:00:00Z", state: 2, reps: 1, lapses: 0, is_new_introduced: false }),
    ),
  );
  const user = userEvent.setup();
  renderRoute("/review");
  await gradeGood(user);
  expect(await screen.findByText(/Đã ôn xong 1 thẻ/)).toBeInTheDocument();
  expect(screen.getByRole("link", { name: /Về trang chủ/ })).toHaveAttribute("href", "/");
});

test("done screen offers undo to re-grade the last card of the session", async () => {
  let bodies: unknown[] = [];
  server.use(
    me,
    http.get("/api/review/queue", () => HttpResponse.json(queue([mk("c1", "alpha")]))),
    http.post("/api/review/grade", async ({ request }) => {
      bodies.push(await request.json());
      return HttpResponse.json({ card_id: "c1", due: "2026-12-06T00:00:00Z", state: 2, reps: 1, lapses: 0, is_new_introduced: false });
    }),
  );
  const user = userEvent.setup();
  renderRoute("/review");
  await gradeGood(user);
  expect(await screen.findByText(/Đã ôn xong 1 thẻ/)).toBeInTheDocument();
  // The last graded card is still re-gradable from the done screen.
  await user.click(await screen.findByTestId("undo-card"));
  expect(await screen.findByText("alpha")).toBeInTheDocument();
  await gradeGood(user);
  await waitFor(() => expect(bodies).toHaveLength(2));
  expect((bodies[1] as { card_id: string }).card_id).toBe("c1");
});

test("empty queue shows the empty state with a link home", async () => {
  server.use(me, http.get("/api/review/queue", () => HttpResponse.json(queue([], 0))));
  renderRoute("/review");
  expect(await screen.findByText(/Không có thẻ để ôn/)).toBeInTheDocument();
  expect(screen.getByRole("link", { name: /Về trang chủ/ })).toHaveAttribute("href", "/");
});

test("book and section params are forwarded to the queue request", async () => {
  let url: URL | null = null;
  server.use(
    me,
    http.get("/api/review/queue", ({ request }) => {
      url = new URL(request.url);
      return HttpResponse.json(two);
    }),
  );
  renderRoute("/review?book=ielts-vocab&section=sec-1");
  expect(await screen.findByText("alpha")).toBeInTheDocument();
  expect(url!.searchParams.get("book")).toBe("ielts-vocab");
  expect(url!.searchParams.get("section")).toBe("sec-1");
});

test("a failing grade still advances and shows a non-blocking notice", async () => {
  server.use(
    me,
    http.get("/api/review/queue", () => HttpResponse.json(two)),
    http.post("/api/review/grade", () => HttpResponse.json({ detail: "boom" }, { status: 500 })),
  );
  const user = userEvent.setup();
  renderRoute("/review");
  await gradeGood(user);
  expect(await screen.findByText("beta")).toBeInTheDocument();
  expect(screen.getByText("2/2")).toBeInTheDocument();
  expect(await screen.findByText(/Chưa lưu được điểm/)).toBeInTheDocument();
});

test("resume: a cached stale queue is dropped on open, never shown", async () => {
  const client = createQueryClient();
  client.setQueryData(["queue", { book: undefined, section: undefined }], queue([mk("old", "stale-card")], 0));
  server.use(me, http.get("/api/review/queue", () => HttpResponse.json(queue([mk("new", "fresh-card")]))));
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/review"]}>
        <Review />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  expect(screen.queryByText("stale-card")).not.toBeInTheDocument();
  expect(screen.getByText("Đang tải thẻ…")).toBeInTheDocument();
  expect(await screen.findByText("fresh-card")).toBeInTheDocument();
  expect(screen.queryByText("stale-card")).not.toBeInTheDocument();
});

test("shows a loading placeholder while the queue is fetching", async () => {
  server.use(
    me,
    http.get("/api/review/queue", async () => {
      await delay(150);
      return HttpResponse.json(two);
    }),
  );
  renderRoute("/review");
  expect(await screen.findByText("Đang tải thẻ…")).toBeInTheDocument();
  expect(await screen.findByText("alpha")).toBeInTheDocument();
});

test("a queue error shows a message with retry and home link", async () => {
  server.use(me, http.get("/api/review/queue", () => HttpResponse.json({ detail: "x" }, { status: 500 })));
  renderRoute("/review");
  expect(await screen.findByText("Không tải được thẻ.")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Thử lại" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: /Về trang chủ/ })).toHaveAttribute("href", "/");
});

test("exit button navigates home", async () => {
  server.use(me, http.get("/api/review/queue", () => HttpResponse.json(two)));
  const { router } = renderRoute("/review");
  expect(await screen.findByTestId("exit-review")).toBeInTheDocument();
  await userEvent.click(screen.getByTestId("exit-review"));
  expect(router.state.location.pathname).toBe("/");
});

test("suspend via Biết rồi: posts suspend, advances, does not post a grade", async () => {
  const gradeBodies: unknown[] = [];
  let suspendBody: unknown = null;
  server.use(
    me,
    http.get("/api/review/queue", () => HttpResponse.json(two)),
    http.post("/api/review/grade", async ({ request }) => {
      gradeBodies.push(await request.json());
      return HttpResponse.json({ card_id: "c1", due: "2026-12-06T00:00:00Z", state: 2, reps: 1, lapses: 0, is_new_introduced: false });
    }),
    http.post("/api/review/suspend", async ({ request }) => {
      suspendBody = await request.json();
      return HttpResponse.json({ ok: true });
    }),
  );
  const user = userEvent.setup();
  const { router } = renderRoute("/review");
  await user.click(await screen.findByText("alpha"));
  await user.click(await screen.findByRole("button", { name: "Hiện đáp án" }));
  await user.click(await screen.findByTestId("know-card"));
  expect(await screen.findByText("beta")).toBeInTheDocument();
  expect(await screen.findByText("2/2")).toBeInTheDocument();
  await waitFor(() => expect(suspendBody).toMatchObject({ card_id: "c1" }));
  expect(gradeBodies).toHaveLength(0); // suspend never grades
  expect(router.state.location.pathname).toBe("/review");
});

test("a failed suspend keeps the card and shows a non-blocking notice", async () => {
  server.use(
    me,
    http.get("/api/review/queue", () => HttpResponse.json(two)),
    http.post("/api/review/suspend", () => HttpResponse.json({ detail: "boom" }, { status: 500 })),
  );
  const user = userEvent.setup();
  renderRoute("/review");
  await user.click(await screen.findByText("alpha"));
  await user.click(await screen.findByRole("button", { name: "Hiện đáp án" }));
  await user.click(await screen.findByTestId("know-card"));
  // Card stays; no advance.
  expect(screen.getByText("alpha")).toBeInTheDocument();
  expect(screen.getByText("1/2")).toBeInTheDocument();
  expect(await screen.findByText(/Chưa suspend được thẻ/)).toBeInTheDocument();
});

test("a previously graded card keeps its undo button after a failed suspend", async () => {
  server.use(
    me,
    http.get("/api/review/queue", () => HttpResponse.json(two)),
    http.post("/api/review/grade", () =>
      HttpResponse.json({ card_id: "c1", due: "2026-12-06T00:00:00Z", state: 2, reps: 1, lapses: 0, is_new_introduced: false }),
    ),
    http.post("/api/review/suspend", () => HttpResponse.json({ detail: "boom" }, { status: 500 })),
  );
  const user = userEvent.setup();
  renderRoute("/review");
  // Grade alpha Good → beta shows with the undo button.
  await gradeGood(user);
  expect(await screen.findByText("beta")).toBeInTheDocument();
  expect(screen.getByTestId("undo-card")).toBeInTheDocument();
  // Suspend beta but the request FAILS → beta stays AND the undo for alpha survives.
  await user.click(await screen.findByRole("button", { name: "Hiện đáp án" }));
  await user.click(await screen.findByTestId("know-card"));
  expect(await screen.findByText(/Chưa suspend được thẻ/)).toBeInTheDocument();
  expect(screen.getByText("beta")).toBeInTheDocument();
  expect(screen.getByTestId("undo-card")).toBeInTheDocument();
});

test("keyboard 1-4 still grades while the suspend row is rendered", async () => {
  server.use(
    me,
    http.get("/api/review/queue", () => HttpResponse.json(two)),
    http.post("/api/review/grade", () =>
      HttpResponse.json({ card_id: "c1", due: "2026-12-06T00:00:00Z", state: 2, reps: 1, lapses: 0, is_new_introduced: false }),
    ),
  );
  const user = userEvent.setup();
  renderRoute("/review");
  await user.click(await screen.findByText("alpha"));
  await user.click(await screen.findByRole("button", { name: "Hiện đáp án" }));
  expect(screen.getByTestId("know-card")).toBeInTheDocument(); // new buttons present
  await user.keyboard("4");
  expect(await screen.findByText("beta")).toBeInTheDocument();
});

test("undo returns to the previous card and re-grades it", async () => {
  const gradeBodies: unknown[] = [];
  server.use(
    me,
    http.get("/api/review/queue", () => HttpResponse.json(two)),
    http.post("/api/review/grade", async ({ request }) => {
      gradeBodies.push(await request.json());
      return HttpResponse.json({ card_id: "c1", due: "2026-12-06T00:00:00Z", state: 2, reps: 1, lapses: 0, is_new_introduced: false });
    }),
  );
  const user = userEvent.setup();
  renderRoute("/review");
  // Grade card 1 (alpha) as Good → card 2 (beta) shows with the undo button.
  await gradeGood(user);
  expect(await screen.findByText("beta")).toBeInTheDocument();
  const undo = await screen.findByTestId("undo-card");
  expect(undo).toHaveAccessibleName(/Quay lại thẻ trước/);
  // Click undo → card 1 (alpha) front shows again.
  await user.click(undo);
  expect(await screen.findByText("alpha")).toBeInTheDocument();
  expect(screen.getByText("1/2")).toBeInTheDocument();
  // Re-grade card 1 as Easy → the grade endpoint receives rating 4 for c1.
  await user.click(await screen.findByRole("button", { name: "Hiện đáp án" }));
  await user.click(await screen.findByRole("button", { name: /Easy/ }));
  await waitFor(() =>
    expect(gradeBodies).toEqual(
      expect.arrayContaining([expect.objectContaining({ card_id: "c1", rating: 4 })]),
    ),
  );
  // Double-grade tradeoff: c1 was graded twice (Good then Easy) in this session.
  expect(gradeBodies).toHaveLength(2);
});

test("undo is hidden when the previous card was suspended", async () => {
  server.use(
    me,
    http.get("/api/review/queue", () => HttpResponse.json(two)),
    http.post("/api/review/suspend", () => HttpResponse.json({ ok: true })),
    http.post("/api/review/grade", () =>
      HttpResponse.json({ card_id: "c1", due: "2026-12-06T00:00:00Z", state: 2, reps: 1, lapses: 0, is_new_introduced: false }),
    ),
  );
  const user = userEvent.setup();
  renderRoute("/review");
  await user.click(await screen.findByText("alpha"));
  await user.click(await screen.findByRole("button", { name: "Hiện đáp án" }));
  await user.click(await screen.findByTestId("know-card"));
  expect(await screen.findByText("beta")).toBeInTheDocument();
  expect(screen.queryByTestId("undo-card")).not.toBeInTheDocument();
});
