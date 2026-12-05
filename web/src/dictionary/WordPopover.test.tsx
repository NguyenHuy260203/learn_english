import { describe, it, expect, vi, beforeEach } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { server } from "../test/server";
import { renderWithProviders } from "../test/utils";
import { WordPopover } from "./WordPopover";
import { playAudio } from "./audio";

vi.mock("./audio", () => ({ playAudio: vi.fn() }));

const entry = {
  word: "serene", pos: "adjective", ipa_uk: "/səˈriːn/", ipa_us: "/səˈriːn/",
  audio_uk: "https://x/uk.mp3", audio_us: null,
  definitions: [{ text: "calm and peaceful" }, "quiet"], url: null,
};

beforeEach(() => vi.mocked(playAudio).mockClear());

describe("WordPopover", () => {
  it("shows found entry, only UK play, and plays audio", async () => {
    server.use(http.get("*/api/dictionary/lookup", () =>
      HttpResponse.json({ found: true, query: "serene", matched_via: "exact", entry, fallback_url: "https://o/x" })));
    renderWithProviders(<WordPopover word="serene" onClose={() => {}} />);
    expect(await screen.findByText("calm and peaceful")).toBeInTheDocument();
    expect(screen.getAllByText(/\/səˈriːn\//).length).toBeGreaterThan(0);
    expect(screen.queryByRole("button", { name: /US/ })).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: /UK/ }));
    expect(playAudio).toHaveBeenCalledWith("https://x/uk.mp3");
  });

  it("not found shows Oxford link in new tab", async () => {
    server.use(http.get("*/api/dictionary/lookup", () =>
      HttpResponse.json({ found: false, query: "zzz", matched_via: "none", entry: null, fallback_url: "https://o/zzz" })));
    renderWithProviders(<WordPopover word="zzz" onClose={() => {}} />);
    const a = await screen.findByRole("link", { name: /Oxford/ });
    expect(a).toHaveAttribute("href", "https://o/zzz");
    expect(a).toHaveAttribute("target", "_blank");
    expect(a).toHaveAttribute("rel", expect.stringContaining("noopener"));
  });

  it("does not crash on odd definitions shape", async () => {
    server.use(http.get("*/api/dictionary/lookup", () =>
      HttpResponse.json({ found: true, query: "a", matched_via: "exact", entry: { ...entry, definitions: 42 }, fallback_url: "u" })));
    renderWithProviders(<WordPopover word="a" onClose={() => {}} />);
    expect(await screen.findByText("serene")).toBeInTheDocument();
  });

  it("Escape and outside click call onClose", async () => {
    server.use(http.get("*/api/dictionary/lookup", () =>
      HttpResponse.json({ found: false, query: "q", matched_via: "none", entry: null, fallback_url: "https://o/q" })));
    const onClose = vi.fn();
    renderWithProviders(<div><p>outside</p><WordPopover word="q" onClose={onClose} /></div>);
    await screen.findByRole("link");
    await userEvent.keyboard("{Escape}");
    expect(onClose).toHaveBeenCalledTimes(1);
    await userEvent.click(screen.getByText("outside"));
    await waitFor(() => expect(onClose).toHaveBeenCalledTimes(2));
  });
});
