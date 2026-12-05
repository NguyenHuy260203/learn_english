import { describe, it, expect } from "vitest";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { server } from "../test/server";
import { renderWithProviders } from "../test/utils";
import { ClickableText } from "./ClickableText";

describe("ClickableText", () => {
  it("opens a popover for the punctuation-stripped word, one at a time", async () => {
    const qs: string[] = [];
    server.use(http.get("*/api/dictionary/lookup", ({ request }) => {
      const q = new URL(request.url).searchParams.get("q")!;
      qs.push(q);
      return HttpResponse.json({ found: false, query: q, matched_via: "none", entry: null, fallback_url: `https://o/${q}` });
    }));
    renderWithProviders(<ClickableText text={'He said, "hello" world!'} />);
    expect(screen.getAllByRole("button").map((b) => b.textContent)).toEqual(["He", "said", "hello", "world"]);

    screen.getByRole("button", { name: "hello" }).focus();
    await userEvent.keyboard("{Enter}");
    expect(await screen.findByRole("link", { name: /Oxford/ })).toHaveAttribute("href", "https://o/hello");
    expect(qs).toEqual(["hello"]);

    await userEvent.click(screen.getByRole("button", { name: "world" }));
    expect(await screen.findByRole("link", { name: /Oxford/ })).toHaveAttribute("href", "https://o/world");
    expect(screen.getAllByRole("dialog")).toHaveLength(1);
  });
});
