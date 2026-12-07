import { screen, waitFor, fireEvent } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { server } from "../test/server";
import { renderRoute } from "../test/utils";
import { homeHandlers } from "../test/homeMocks";
import type { CatalogOut, CurrentStateOut } from "../api/types";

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
          due_count: 0,
          new_count: 20,
          total_cards: 100,
          done_cards: 50,
          sections: [
            { id: "sec-1", order: 1, label: "Unit 1", title: "Education", due_count: 0, new_count: 17, total_cards: 40, done_cards: 40 },
            { id: "sec-2", order: 2, label: "Unit 2", title: "Health", due_count: 0, new_count: 0, total_cards: 60, done_cards: 10 },
          ],
        },
        {
          id: "book-empty",
          slug: "empty",
          title: "Empty Book",
          track: "collocation",
          grouping_label: "Unit",
          order: 2,
          due_count: 0,
          new_count: 0,
          total_cards: 0,
          done_cards: 0,
          sections: [],
        },
      ],
    },
  ],
};

const goalState = (over: Partial<CurrentStateOut> = {}): CurrentStateOut => ({
  week_start: "2026-12-01",
  goal: null,
  reminder: true,
  suggested_target: 50,
  points_total: 0,
  streak: { current_weeks: 0, best_weeks: 0, active: false },
  ...over,
});

function mountAt(path = "/goal", over: Partial<CurrentStateOut> = {}) {
  server.use(
    me,
    http.get("/api/catalog", () => HttpResponse.json(catalog)),
    http.get("/api/goals/current", () => HttpResponse.json(goalState(over))),
  );
  return renderRoute(path);
}

test("selecting a book shows its new_count and pre-fills target = min(suggested, newRemaining)", async () => {
  mountAt();
  await screen.findByLabelText("Theo sách");
  await userEvent.selectOptions(screen.getByLabelText("Chọn sách"), "book-1");
  expect(screen.getByText(/20 thẻ mới/)).toBeInTheDocument();
  const target = screen.getByLabelText("Số thẻ mới mục tiêu") as HTMLInputElement;
  expect(target.value).toBe("20"); // min(50, 20)
});

test("target above newRemaining clamps to newRemaining; below 1 clamps to 1", async () => {
  mountAt();
  await screen.findByLabelText("Theo sách");
  await userEvent.selectOptions(screen.getByLabelText("Chọn sách"), "book-1");
  const target = screen.getByLabelText("Số thẻ mới mục tiêu") as HTMLInputElement;
  fireEvent.change(target, { target: { value: "99" } });
  expect(target.value).toBe("20");
  fireEvent.change(target, { target: { value: "0" } });
  expect(target.value).toBe("1");
});

test("submit posts book scope then navigates home", async () => {
  let posted: unknown = null;
  const { router } = mountAt();
  server.use(
    ...homeHandlers({ catalog }),
    http.post("/api/goals", async ({ request }) => {
      posted = await request.json();
      return HttpResponse.json({
        id: "g1", week_start: "2026-12-01", scope_type: "book",
        scope_ref: { book_id: "book-1" }, target_new_cards: 20,
        achieved_new_cards: 0, status: "active", completed_at: null,
      });
    }),
  );
  await screen.findByLabelText("Theo sách");
  await userEvent.selectOptions(screen.getByLabelText("Chọn sách"), "book-1");
  await userEvent.click(screen.getByRole("button", { name: "Đặt mục tiêu" }));
  await waitFor(() => expect(router.state.location.pathname).toBe("/"));
  expect(posted).toEqual({ scope_type: "book", scope_ref: { book_id: "book-1" }, target_new_cards: 20 });
});

test("section scope posts a section_id ref", async () => {
  let posted: unknown = null;
  const { router } = mountAt();
  server.use(
    ...homeHandlers({ catalog }),
    http.post("/api/goals", async ({ request }) => {
      posted = await request.json();
      return HttpResponse.json({
        id: "g1", week_start: "2026-12-01", scope_type: "section",
        scope_ref: { section_id: "sec-1" }, target_new_cards: 17,
        achieved_new_cards: 0, status: "active", completed_at: null,
      });
    }),
  );
  await screen.findByLabelText("Theo phần");
  await userEvent.click(screen.getByLabelText("Theo phần"));
  await userEvent.selectOptions(screen.getByLabelText("Chọn phần"), "sec-1");
  await userEvent.click(screen.getByRole("button", { name: "Đặt mục tiêu" }));
  await waitFor(() => expect(router.state.location.pathname).toBe("/"));
  expect(posted).toEqual({ scope_type: "section", scope_ref: { section_id: "sec-1" }, target_new_cards: 17 });
});

test("scope with 0 new cards disables submit and shows a message", async () => {
  mountAt();
  await screen.findByLabelText("Theo sách");
  await userEvent.selectOptions(screen.getByLabelText("Chọn sách"), "book-empty");
  expect(screen.getByText("Phạm vi này không còn thẻ mới")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Đặt mục tiêu" })).toBeDisabled();
});

test("hand-pick scope posts checked card_ids with target clamped to the new-count", async () => {
  let posted: unknown = null;
  const { router } = mountAt();
  server.use(
    ...homeHandlers({ catalog }),
    http.get("/api/catalog/sections/:id/items", ({ params }) =>
      HttpResponse.json({
        section_id: params.id,
        items: [
          {
            item_id: "it-1", order: 1, kind: "collocation", term: "set up",
            cards: [
              { card_id: "c1", template: "term", order: 0, is_new: true },
              { card_id: "c2", template: "example", order: 1, is_new: true },
            ],
          },
        ],
      }),
    ),
    http.post("/api/goals", async ({ request }) => {
      posted = await request.json();
      return HttpResponse.json({
        id: "g1", week_start: "2026-12-01", scope_type: "cardset",
        scope_ref: { card_ids: ["c1", "c2"] }, target_new_cards: 2,
        achieved_new_cards: 0, status: "active", completed_at: null,
      });
    }),
  );
  await screen.findByLabelText("Tự chọn thẻ");
  await userEvent.click(screen.getByLabelText("Tự chọn thẻ"));
  await userEvent.selectOptions(await screen.findByLabelText("Chọn phần"), "sec-1");
  await userEvent.click(await screen.findByRole("checkbox", { name: "set up · term" }));
  await userEvent.click(screen.getByRole("checkbox", { name: "set up · example" }));
  await userEvent.click(screen.getByRole("button", { name: "Đặt mục tiêu" }));
  await waitFor(() => expect(router.state.location.pathname).toBe("/"));
  expect(posted).toEqual({
    scope_type: "cardset", scope_ref: { card_ids: ["c1", "c2"] }, target_new_cards: 2,
  });
});

test("a 409 from POST shows the already-completed notice without crashing", async () => {
  mountAt();
  server.use(
    http.post("/api/goals", () =>
      HttpResponse.json({ detail: "goal already completed" }, { status: 409 }),
    ),
  );
  await screen.findByLabelText("Theo sách");
  await userEvent.selectOptions(screen.getByLabelText("Chọn sách"), "book-1");
  await userEvent.click(screen.getByRole("button", { name: "Đặt mục tiêu" }));
  expect(await screen.findByText(/đã hoàn thành/)).toBeInTheDocument();
});

test("a section with empty title shows no dangling em-dash in the option", async () => {
  const noTitle: CatalogOut = structuredClone(catalog);
  noTitle.tracks[0].books[0].sections[0].title = "";
  server.use(
    me,
    http.get("/api/catalog", () => HttpResponse.json(noTitle)),
    http.get("/api/goals/current", () => HttpResponse.json(goalState())),
  );
  renderRoute("/goal");
  await screen.findByLabelText("Theo phần");
  await userEvent.click(screen.getByLabelText("Theo phần"));
  const select = screen.getByLabelText("Chọn phần") as HTMLSelectElement;
  const option = select.querySelector<HTMLOptionElement>('option[value="sec-1"]');
  expect(option?.textContent).toBe("IELTS Vocabulary · Unit 1");
  expect(option?.textContent).not.toMatch(/—\s*$/);
});
