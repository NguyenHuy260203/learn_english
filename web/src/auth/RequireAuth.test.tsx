import { screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { server } from "../test/server";
import { renderRoute } from "../test/utils";

const me = (onboarded: boolean) =>
  http.get("/api/me", () =>
    HttpResponse.json({ id: "u1", email: "a@b.co", pace: "standard", onboarded }),
  );

test("401 at / redirects to /login without rendering the child", async () => {
  server.use(http.get("/api/me", () => HttpResponse.json({ detail: "no" }, { status: 401 })));
  const { router } = renderRoute("/");
  await waitFor(() => expect(router.state.location.pathname).toBe("/login"));
  expect(screen.queryByText("Home")).not.toBeInTheDocument();
});

test("not onboarded at / redirects to /onboarding", async () => {
  server.use(me(false));
  const { router } = renderRoute("/");
  await waitFor(() => expect(router.state.location.pathname).toBe("/onboarding"));
  expect(screen.queryByText("Home")).not.toBeInTheDocument();
});

test("onboarded at / renders the protected child", async () => {
  server.use(me(true));
  const { router } = renderRoute("/");
  expect(await screen.findByText("Home")).toBeInTheDocument();
  expect(router.state.location.pathname).toBe("/");
});

test("onboarded at /onboarding redirects to /", async () => {
  server.use(me(true));
  const { router } = renderRoute("/onboarding");
  await waitFor(() => expect(router.state.location.pathname).toBe("/"));
  expect(await screen.findByText("Home")).toBeInTheDocument();
});
