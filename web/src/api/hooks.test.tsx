import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { server } from "../test/server";
import { renderWithProviders } from "../test/utils";
import { useMe, useLogin, useSetGoal, useSectionItems, useGoalCurrent } from "./hooks";
import type { GoalInput } from "./types";

const user = { id: "u1", email: "a@b.c", pace: "standard", onboarded: true };

const goalOut = {
  id: "g1",
  week_start: "2026-12-01",
  scope_type: "book",
  scope_ref: { book_id: "b1" },
  target_new_cards: 10,
  achieved_new_cards: 0,
  status: "active",
  completed_at: null,
};

function MeProbe() {
  const { data, error, isPending } = useMe();
  if (isPending) return <p>loading</p>;
  if (error) return <p>error {(error as { status?: number }).status}</p>;
  return <p>user {data!.email}</p>;
}

function LoginProbe() {
  const me = useMe();
  const login = useLogin();
  return (
    <div>
      <p>{me.data ? `user ${me.data.email}` : me.isPending ? "loading" : "anon"}</p>
      <button onClick={() => login.mutate({ email: "a@b.c", password: "pw" })}>go</button>
    </div>
  );
}

describe("hooks", () => {
  it("useMe resolves the user", async () => {
    server.use(http.get("/api/me", () => HttpResponse.json(user)));
    renderWithProviders(<MeProbe />);
    expect(await screen.findByText("user a@b.c")).toBeInTheDocument();
  });

  it("useMe surfaces 401 status", async () => {
    server.use(http.get("/api/me", () => HttpResponse.json({ detail: "Not authenticated" }, { status: 401 })));
    renderWithProviders(<MeProbe />);
    expect(await screen.findByText("error 401")).toBeInTheDocument();
  });

  it("useLogin posts creds and useMe reflects the user", async () => {
    let loggedIn = false;
    let posted: unknown = null;
    server.use(
      http.get("/api/me", () =>
        loggedIn ? HttpResponse.json(user) : HttpResponse.json({ detail: "Not authenticated" }, { status: 401 }),
      ),
      http.post("/api/auth/login", async ({ request }) => {
        posted = await request.json();
        loggedIn = true;
        return HttpResponse.json(user);
      }),
    );
    renderWithProviders(<LoginProbe />);
    expect(await screen.findByText("anon")).toBeInTheDocument();
    screen.getByText("go").click();
    await waitFor(() => expect(screen.getByText("user a@b.c")).toBeInTheDocument());
    expect(posted).toEqual({ email: "a@b.c", password: "pw" });
  });

  it("useSetGoal posts the GoalInput body and returns the GoalOut", async () => {
    let posted: unknown = null;
    server.use(
      http.post("/api/goals", async ({ request }) => {
        posted = await request.json();
        return HttpResponse.json(goalOut);
      }),
    );
    const body: GoalInput = {
      scope_type: "book",
      scope_ref: { book_id: "b1" },
      target_new_cards: 10,
    };
    function Probe() {
      const m = useSetGoal();
      return (
        <div>
          <button onClick={() => m.mutate(body)}>go</button>
          <p>{m.data ? `goal ${m.data.id}` : "idle"}</p>
        </div>
      );
    }
    renderWithProviders(<Probe />);
    screen.getByText("go").click();
    expect(await screen.findByText("goal g1")).toBeInTheDocument();
    expect(posted).toEqual(body);
  });

  it("useSetGoal success invalidates ['goal','current'] (refetch)", async () => {
    let currentCalls = 0;
    server.use(
      http.get("/api/goals/current", () => {
        currentCalls += 1;
        return HttpResponse.json({
          week_start: "2026-12-01",
          goal: null,
          reminder: true,
          suggested_target: 50,
          points_total: 0,
          streak: { current_weeks: 0, best_weeks: 0, active: false },
        });
      }),
      http.post("/api/goals", () => HttpResponse.json(goalOut)),
    );
    function Probe() {
      const current = useGoalCurrent();
      const m = useSetGoal();
      return (
        <div>
          <p>calls {currentCalls}</p>
          <p>{current.data ? "loaded" : "pending"}</p>
          <button onClick={() => m.mutate({ scope_type: "book", scope_ref: { book_id: "b1" }, target_new_cards: 10 })}>go</button>
        </div>
      );
    }
    renderWithProviders(<Probe />);
    expect(await screen.findByText("loaded")).toBeInTheDocument();
    expect(currentCalls).toBe(1);
    screen.getByText("go").click();
    await waitFor(() => expect(currentCalls).toBe(2));
  });

  it("useSectionItems(null) is disabled (no request fires)", () => {
    // No MSW handler registered: onUnhandledRequest:"error" would fail if a request fired.
    function Probe() {
      const q = useSectionItems(null);
      return <p>{q.fetchStatus === "idle" && q.isPending ? "disabled" : "active"}</p>;
    }
    renderWithProviders(<Probe />);
    expect(screen.getByText("disabled")).toBeInTheDocument();
  });

  it("useSectionItems(id) GETs the section items endpoint", async () => {
    const out = {
      section_id: "sec-1",
      items: [
        {
          item_id: "it-1",
          order: 1,
          kind: "collocation",
          term: "set up",
          cards: [{ card_id: "c-1", template: "term", order: 0, is_new: true }],
        },
      ],
    };
    let requestedUrl = "";
    server.use(
      http.get("/api/catalog/sections/:id/items", ({ request }) => {
        requestedUrl = new URL(request.url).pathname;
        return HttpResponse.json(out);
      }),
    );
    function Probe() {
      const q = useSectionItems("sec-1");
      return <p>{q.data ? `term ${q.data.items[0].term}` : "pending"}</p>;
    }
    renderWithProviders(<Probe />);
    expect(await screen.findByText("term set up")).toBeInTheDocument();
    expect(requestedUrl).toBe("/api/catalog/sections/sec-1/items");
  });
});
