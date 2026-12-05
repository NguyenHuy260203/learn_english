import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { server } from "../test/server";
import { homeHandlers } from "../test/homeMocks";
import { renderRoute } from "../test/utils";

async function fill(email: string, password: string) {
  const user = userEvent.setup();
  await user.type(screen.getByLabelText(/email/i), email);
  await user.type(screen.getByLabelText(/mật khẩu/i), password);
  await user.keyboard("{Enter}");
}

test("valid credentials navigate to /", async () => {
  server.use(
    ...homeHandlers(),
    http.get("/api/me", () =>
      HttpResponse.json({ id: "u1", email: "a@b.co", pace: "standard", onboarded: true }),
    ),
    http.post("/api/auth/login", () => HttpResponse.json({ id: "u1", email: "a@b.co" })),
  );
  const { router } = renderRoute("/login");
  await fill("a@b.co", "password1");
  await waitFor(() => expect(router.state.location.pathname).toBe("/"));
  expect(await screen.findByRole("heading", { name: "Trang chủ" })).toBeInTheDocument();
});

test("401 shows invalid-credentials message and stays on /login", async () => {
  server.use(
    http.post("/api/auth/login", () => HttpResponse.json({ detail: "bad" }, { status: 401 })),
  );
  const { router } = renderRoute("/login");
  await fill("a@b.co", "wrongpass1");
  expect(await screen.findByText("Email hoặc mật khẩu không đúng")).toBeInTheDocument();
  expect(router.state.location.pathname).toBe("/login");
});

test("429 shows rate-limit message", async () => {
  server.use(
    http.post("/api/auth/login", () => HttpResponse.json({ detail: "slow" }, { status: 429 })),
  );
  renderRoute("/login");
  await fill("a@b.co", "password1");
  expect(await screen.findByText("Quá nhiều lần thử, vui lòng đợi một lát")).toBeInTheDocument();
});

test("links to /register", () => {
  renderRoute("/login");
  expect(screen.getByRole("link", { name: /đăng ký/i })).toHaveAttribute("href", "/register");
});
