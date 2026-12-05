import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { server } from "../test/server";
import { renderWithProviders } from "../test/utils";
import { useMe, useLogin } from "./hooks";

const user = { id: "u1", email: "a@b.c", pace: "standard", onboarded: true };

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
});
