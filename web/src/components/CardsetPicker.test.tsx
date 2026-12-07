import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { vi } from "vitest";
import { server } from "../test/server";
import { renderWithProviders } from "../test/utils";
import CardsetPicker from "./CardsetPicker";
import type { CatalogOut, SectionItemsOut } from "../api/types";

const catalog: CatalogOut = {
  tracks: [
    {
      track: "collocation",
      books: [
        {
          id: "book-1",
          slug: "b",
          title: "IELTS Vocabulary",
          track: "collocation",
          grouping_label: "Unit",
          order: 1,
          due_count: 0,
          new_count: 3,
          total_cards: 10,
          done_cards: 2,
          sections: [
            { id: "sec-1", order: 1, label: "Unit 1", title: "Education", due_count: 0, new_count: 2, total_cards: 4, done_cards: 2 },
            { id: "sec-empty", order: 2, label: "Unit 2", title: "Health", due_count: 0, new_count: 0, total_cards: 6, done_cards: 0 },
          ],
        },
      ],
    },
  ],
};

const sec1Items: SectionItemsOut = {
  section_id: "sec-1",
  items: [
    {
      item_id: "it-1",
      order: 1,
      kind: "collocation",
      term: "set up",
      cards: [
        { card_id: "c-new1", template: "term", order: 0, is_new: true },
        { card_id: "c-seen", template: "example", order: 1, is_new: false },
      ],
    },
    {
      item_id: "it-2",
      order: 2,
      kind: "collocation",
      term: "carry out",
      cards: [{ card_id: "c-new2", template: "term", order: 0, is_new: true }],
    },
  ],
};

function handlers() {
  return [
    http.get("/api/catalog", () => HttpResponse.json(catalog)),
    http.get("/api/catalog/sections/:id/items", ({ params }) =>
      HttpResponse.json(params.id === "sec-1" ? sec1Items : { section_id: params.id, items: [] }),
    ),
  ];
}

test("picking a section loads its cards and marks new vs seen", async () => {
  server.use(...handlers());
  renderWithProviders(<CardsetPicker onChange={vi.fn()} />);
  await userEvent.selectOptions(await screen.findByLabelText("Chọn phần"), "sec-1");
  expect(await screen.findByText("set up")).toBeInTheDocument();
  expect(screen.getAllByText("mới")).toHaveLength(2); // c-new1 + c-new2
  expect(screen.getByRole("checkbox", { name: "carry out · term" })).toBeInTheDocument();
});

test("checking two cards reports those ids and the new-count among them", async () => {
  const onChange = vi.fn();
  server.use(...handlers());
  renderWithProviders(<CardsetPicker onChange={onChange} />);
  await userEvent.selectOptions(await screen.findByLabelText("Chọn phần"), "sec-1");
  await screen.findByText("set up");
  await userEvent.click(screen.getByRole("checkbox", { name: "set up · term" })); // new
  await userEvent.click(screen.getByRole("checkbox", { name: "set up · example" })); // seen
  expect(onChange).toHaveBeenLastCalledWith(["c-new1", "c-seen"], 1);
});

test("'select all new' checks exactly the new cards", async () => {
  const onChange = vi.fn();
  server.use(...handlers());
  renderWithProviders(<CardsetPicker onChange={onChange} />);
  await userEvent.selectOptions(await screen.findByLabelText("Chọn phần"), "sec-1");
  await screen.findByText("set up");
  await userEvent.click(screen.getByRole("button", { name: /Chọn tất cả thẻ mới/ }));
  expect(screen.getByRole("checkbox", { name: "set up · term" })).toBeChecked();
  expect(screen.getByRole("checkbox", { name: "carry out · term" })).toBeChecked();
  expect(screen.getByRole("checkbox", { name: "set up · example" })).not.toBeChecked();
  expect(onChange).toHaveBeenLastCalledWith(["c-new1", "c-new2"], 2);
});

test("a section with no cards shows an empty message and reports ([],0)", async () => {
  const onChange = vi.fn();
  server.use(...handlers());
  renderWithProviders(<CardsetPicker onChange={onChange} />);
  await userEvent.selectOptions(await screen.findByLabelText("Chọn phần"), "sec-empty");
  expect(await screen.findByText(/Phần này chưa có thẻ/)).toBeInTheDocument();
  expect(onChange).toHaveBeenLastCalledWith([], 0);
});

test("a section with empty title shows no dangling em-dash in the option", async () => {
  const noTitle: CatalogOut = structuredClone(catalog);
  noTitle.tracks[0].books[0].sections[1].title = "";
  server.use(
    http.get("/api/catalog", () => HttpResponse.json(noTitle)),
    http.get("/api/catalog/sections/:id/items", ({ params }) =>
      HttpResponse.json(params.id === "sec-1" ? sec1Items : { section_id: params.id, items: [] }),
    ),
  );
  renderWithProviders(<CardsetPicker onChange={vi.fn()} />);
  const select = await screen.findByLabelText("Chọn phần") as HTMLSelectElement;
  const option = select.querySelector<HTMLOptionElement>('option[value="sec-empty"]');
  expect(option?.textContent).toBe("IELTS Vocabulary · Unit 2");
  expect(option?.textContent).not.toMatch(/—\s*$/);
});
