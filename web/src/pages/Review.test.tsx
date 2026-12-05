import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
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
