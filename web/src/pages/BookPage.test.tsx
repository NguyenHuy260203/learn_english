import { screen } from "@testing-library/react";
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
