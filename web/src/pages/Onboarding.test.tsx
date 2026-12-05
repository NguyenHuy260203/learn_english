import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { server } from "../test/server";
import { homeHandlers } from "../test/homeMocks";
import { renderRoute } from "../test/utils";

test("picking standard PATCHes /api/me/pace and navigates to /", async () => {
  let body: unknown;
  server.use(
    ...homeHandlers(),
    http.get("/api/me", () =>
      HttpResponse.json({ id: "u1", email: "a@b.co", pace: "standard", onboarded: false }),
    ),
    http.patch("/api/me/pace", async ({ request }) => {
      body = await request.json();
      return HttpResponse.json({ id: "u1", email: "a@b.co", pace: "standard", onboarded: true });
    }),
  );
  const { router } = renderRoute("/onboarding");
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: /standard/i }));
  await waitFor(() => expect(router.state.location.pathname).toBe("/"));
  expect(body).toEqual({ pace: "standard" });
  expect(await screen.findByRole("heading", { name: "Trang chủ" })).toBeInTheDocument();
});

test("options are keyboard selectable", async () => {
  server.use(
    ...homeHandlers(),
    http.get("/api/me", () =>
      HttpResponse.json({ id: "u1", email: "a@b.co", pace: "standard", onboarded: false }),
    ),
    http.patch("/api/me/pace", () =>
      HttpResponse.json({ id: "u1", email: "a@b.co", pace: "chill", onboarded: true }),
    ),
  );
  const { router } = renderRoute("/onboarding");
  const user = userEvent.setup();
  const chill = await screen.findByRole("button", { name: /chill/i });
  chill.focus();
  await user.keyboard("{Enter}");
  await waitFor(() => expect(router.state.location.pathname).toBe("/"));
});
