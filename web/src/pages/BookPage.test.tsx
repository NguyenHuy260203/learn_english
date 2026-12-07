import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { server } from "../test/server";
import { renderRoute } from "../test/utils";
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
            {
              id: "sec-1",
              order: 1,
              label: "Unit 1",
              title: "Education",
              due_count: 3,
              new_count: 17,
              total_cards: 40,
              done_cards: 40,
            },
            {
              id: "sec-2",
              order: 2,
              label: "Unit 2",
              title: "Health",
              due_count: 0,
              new_count: 0,
              total_cards: 60,
              done_cards: 10,
            },
            {
              id: "sec-3",
              order: 3,
              label: "Unit 3",
              title: "Work",
              due_count: 0,
              new_count: 0,
              total_cards: 0,
              done_cards: 0,
            },
          ],
        },
      ],
    },
  ],
};

function catalogHandler(c: CatalogOut = catalog) {
  return http.get("/api/catalog", () => HttpResponse.json(c));
}

test("book page shows cover, title and per-unit progress", async () => {
  server.use(me, catalogHandler());
  renderRoute("/book/ielts-vocab");
  expect(await screen.findByRole("heading", { name: "IELTS Vocabulary" })).toBeInTheDocument();
  expect(await screen.findByAltText(/IELTS Vocabulary/)).toHaveAttribute(
    "src",
    "/covers/collocation.png",
  );
  expect(screen.getByText("40/40")).toBeInTheDocument();
  expect(screen.getByText("10/60")).toBeInTheDocument();
});

test("completed unit gets a 'Hoàn thành' badge", async () => {
  server.use(me, catalogHandler());
  renderRoute("/book/ielts-vocab");
  const badge = await screen.findByText("Hoàn thành");
  expect(badge).toBeInTheDocument();
});

test("unit links to review with book and section params", async () => {
  server.use(me, catalogHandler());
  renderRoute("/book/ielts-vocab");
  const link = await screen.findByRole("link", { name: /Unit 1/ });
  expect(link).toHaveAttribute("href", "/review?book=ielts-vocab&section=sec-1");
});

test("book with zero cards shows empty state with action", async () => {
  const empty: CatalogOut = structuredClone(catalog);
  empty.tracks[0].books[0].total_cards = 0;
  empty.tracks[0].books[0].done_cards = 0;
  for (const s of empty.tracks[0].books[0].sections) {
    s.total_cards = 0;
    s.done_cards = 0;
  }
  server.use(me, catalogHandler(empty));
  renderRoute("/book/ielts-vocab");
  expect(await screen.findByText(/Chưa có thẻ nào/)).toBeInTheDocument();
});

test("unknown slug shows not-found message", async () => {
  server.use(me, catalogHandler());
  renderRoute("/book/khong-ton-tai");
  expect(await screen.findByText(/Không tìm thấy sách/)).toBeInTheDocument();
});

test("clicking a unit navigates to its review page", async () => {
  server.use(me, catalogHandler());
  const { router } = renderRoute("/book/ielts-vocab");
  const user = userEvent.setup();
  await user.click(await screen.findByRole("link", { name: /Unit 2/ }));
  await new Promise((r) => setTimeout(r, 0));
  expect(router.state.location.pathname + router.state.location.search).toBe(
    "/review?book=ielts-vocab&section=sec-2",
  );
});

// --- Task 7: two study parts with per-group progress ---

/** Book with sections whose groups have both collocation + sentence cards. */
const twoGroupCatalog: CatalogOut = structuredClone(catalog);
for (const s of twoGroupCatalog.tracks[0].books[0].sections) {
  s.groups =
    s.id === "sec-1"
      ? {
          collocation: { total_cards: 20, done_cards: 5, due_count: 2, new_count: 15 },
          sentence: { total_cards: 20, done_cards: 0, due_count: 0, new_count: 20 },
        }
      : s.id === "sec-2"
        ? {
            collocation: { total_cards: 30, done_cards: 10, due_count: 1, new_count: 20 },
            sentence: { total_cards: 30, done_cards: 30, due_count: 0, new_count: 0 },
          }
        : { collocation: { total_cards: 0, done_cards: 0, due_count: 0, new_count: 0 } };
}

test("book with 2 groups renders one heading + unit list per group with own progress", async () => {
  server.use(me, catalogHandler(twoGroupCatalog));
  renderRoute("/book/ielts-vocab");

  const colHeading = await screen.findByRole("heading", { name: "Học theo collocation" });
  const senHeading = await screen.findByRole("heading", { name: "Học theo câu" });
  expect(colHeading).toBeInTheDocument();
  expect(senHeading).toBeInTheDocument();

  // DOM order is pinned: sentence block must come before collocation block (GROUP_ORDER).
  expect(
    senHeading.compareDocumentPosition(colHeading) & Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();

  // No single combined "Chọn Unit" list when split into groups.
  expect(screen.queryByRole("heading", { name: "Chọn Unit" })).not.toBeInTheDocument();

  // Each heading is followed by exactly one unit list.
  const colBlock = colHeading.closest("section") as HTMLElement;
  const senBlock = senHeading.closest("section") as HTMLElement;
  expect(within(colBlock).getAllByRole("list")).toHaveLength(1);
  expect(within(senBlock).getAllByRole("list")).toHaveLength(1);

  // Per-group progress comes from groups[group], not section totals.
  expect(screen.getByText("5/20")).toBeInTheDocument();
  expect(screen.getByText("0/20")).toBeInTheDocument();
  expect(screen.getByText("10/30")).toBeInTheDocument();
  expect(screen.getByText("30/30")).toBeInTheDocument();
  // Sentence group of sec-2 is complete -> its own badge.
  expect(within(senBlock).getAllByText("Hoàn thành")).toHaveLength(1);

  // Unit links carry the matching group param.
  const colLink = within(colBlock).getByRole("link", { name: /Unit 1/ });
  expect(colLink).toHaveAttribute(
    "href",
    "/review?book=ielts-vocab&section=sec-1&group=collocation",
  );
  const senLink = within(senBlock).getByRole("link", { name: /Unit 1/ });
  expect(senLink).toHaveAttribute("href", "/review?book=ielts-vocab&section=sec-1&group=sentence");
});

test("group with zero total cards is hidden", async () => {
  server.use(me, catalogHandler(twoGroupCatalog));
  renderRoute("/book/ielts-vocab");
  // sec-3 has collocation total 0 and no sentence group -> only sec-1/sec-2 rows in each block.
  const colBlock = (await screen.findByRole("heading", {
    name: "Học theo collocation",
  })).closest("section") as HTMLElement;
  expect(within(colBlock).getAllByRole("listitem")).toHaveLength(2);
  const senBlock = (await screen.findByRole("heading", { name: "Học theo câu" })).closest(
    "section",
  ) as HTMLElement;
  expect(within(senBlock).getAllByRole("listitem")).toHaveLength(2);
});

test("single-group book renders as before without group headings or group param", async () => {
  const single: CatalogOut = structuredClone(catalog);
  for (const s of single.tracks[0].books[0].sections) {
    s.groups = {
      sentence: {
        total_cards: s.total_cards,
        done_cards: s.done_cards,
        due_count: s.due_count,
        new_count: s.new_count,
      },
    };
  }
  server.use(me, catalogHandler(single));
  renderRoute("/book/ielts-vocab");

  expect(await screen.findByRole("heading", { name: /Chọn unit/i })).toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "Học theo collocation" })).not.toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "Học theo câu" })).not.toBeInTheDocument();
  // Existing output unchanged: section totals, no group param.
  expect(screen.getByText("40/40")).toBeInTheDocument();
  const link = await screen.findByRole("link", { name: /Unit 1/ });
  expect(link).toHaveAttribute("href", "/review?book=ielts-vocab&section=sec-1");
});

test("sections without groups render as before", async () => {
  server.use(me, catalogHandler()); // catalog has no groups at all
  renderRoute("/book/ielts-vocab");
  expect(await screen.findByRole("heading", { name: /Chọn unit/i })).toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "Học theo collocation" })).not.toBeInTheDocument();
});
