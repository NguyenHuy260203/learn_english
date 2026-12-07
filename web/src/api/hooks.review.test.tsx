import { describe, expect, it } from "vitest";
import { http, HttpResponse } from "msw";
import { act, screen, waitFor } from "@testing-library/react";
import { server } from "../test/server";
import { renderWithProviders } from "../test/utils";
import { useGrade, useLookup, useQueue } from "./hooks";
import type { GradeOut, LookupOut, QueueOut } from "./types";

const queue: QueueOut = {
  cards: [
    {
      card_id: "c1",
      item_id: "i1",
      track: "collocation",
      template: "term_to_meaning",
      kind: "collocation",
      term: "take part in",
      is_new: true,
      due: null,
      payload: {},
    },
  ],
  due_count: 3,
  new_remaining: 7,
};

describe("useQueue", () => {
  it("fetches the queue and returns it", async () => {
    server.use(http.get("/api/review/queue", () => HttpResponse.json(queue)));
    function Probe() {
      const q = useQueue({});
      return <div>{q.data ? `n=${q.data.cards.length} due=${q.data.due_count}` : "loading"}</div>;
    }
    renderWithProviders(<Probe />);
    expect(await screen.findByText("n=1 due=3")).toBeInTheDocument();
  });

  it("sends book/section/limit and omits absent params", async () => {
    let search = "";
    server.use(
      http.get("/api/review/queue", ({ request }) => {
        search = new URL(request.url).search;
        return HttpResponse.json(queue);
      }),
    );
    function Probe() {
      const q = useQueue({ book: "vocab-merged", section: "sec-1" });
      return <div>{q.isSuccess ? "ok" : "loading"}</div>;
    }
    renderWithProviders(<Probe />);
    await screen.findByText("ok");
    const p = new URLSearchParams(search);
    expect(p.get("book")).toBe("vocab-merged");
    expect(p.get("section")).toBe("sec-1");
    expect(p.has("limit")).toBe(false);
  });

  it("sends group param when given", async () => {
    let search = "";
    server.use(
      http.get("/api/review/queue", ({ request }) => {
        search = new URL(request.url).search;
        return HttpResponse.json(queue);
      }),
    );
    function Probe() {
      const q = useQueue({ group: "sentence" });
      return <div>{q.isSuccess ? "ok" : "loading"}</div>;
    }
    renderWithProviders(<Probe />);
    await screen.findByText("ok");
    const p = new URLSearchParams(search);
    expect(p.get("group")).toBe("sentence");
  });

  it("omits group param when not given", async () => {
    let search = "";
    server.use(
      http.get("/api/review/queue", ({ request }) => {
        search = new URL(request.url).search;
        return HttpResponse.json(queue);
      }),
    );
    function Probe() {
      const q = useQueue({});
      return <div>{q.isSuccess ? "ok" : "loading"}</div>;
    }
    renderWithProviders(<Probe />);
    await screen.findByText("ok");
    const p = new URLSearchParams(search);
    expect(p.has("group")).toBe(false);
  });
});

describe("useGrade", () => {
  it("posts card_id and rating and resolves to GradeOut", async () => {
    let body: unknown = null;
    const out: GradeOut = {
      card_id: "c1",
      due: "2026-12-06T00:00:00Z",
      state: 1,
      reps: 1,
      lapses: 0,
      is_new_introduced: true,
    };
    server.use(
      http.post("/api/review/grade", async ({ request }) => {
        body = await request.json();
        return HttpResponse.json(out);
      }),
    );
    let result: GradeOut | undefined;
    function Probe() {
      const g = useGrade();
      return <button onClick={async () => { result = await g.mutateAsync({ card_id: "c1", rating: 3 }); }}>go</button>;
    }
    renderWithProviders(<Probe />);
    await act(async () => {
      screen.getByText("go").click();
    });
    await waitFor(() => expect(result).toEqual(out));
    expect(body).toEqual({ card_id: "c1", rating: 3 });
  });
});

describe("useLookup", () => {
  it("makes no request when word is null", async () => {
    let calls = 0;
    server.use(
      http.get("/api/dictionary/lookup", () => {
        calls += 1;
        return HttpResponse.json({});
      }),
    );
    function Probe() {
      const q = useLookup(null);
      return <div>{q.fetchStatus}</div>;
    }
    renderWithProviders(<Probe />);
    expect(await screen.findByText("idle")).toBeInTheDocument();
    await new Promise((r) => setTimeout(r, 50));
    expect(calls).toBe(0);
  });

  it("fetches when a word is given", async () => {
    let q = "";
    const out: LookupOut = {
      found: true,
      query: "word",
      matched_via: "exact",
      entry: null,
      fallback_url: "https://example.test/word",
    };
    server.use(
      http.get("/api/dictionary/lookup", ({ request }) => {
        q = new URL(request.url).searchParams.get("q") ?? "";
        return HttpResponse.json(out);
      }),
    );
    function Probe() {
      const r = useLookup("word");
      return <div>{r.data ? `via=${r.data.matched_via}` : "loading"}</div>;
    }
    renderWithProviders(<Probe />);
    expect(await screen.findByText("via=exact")).toBeInTheDocument();
    expect(q).toBe("word");
  });
});
