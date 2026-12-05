import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { server } from "../test/server";
import { renderRoute } from "../test/utils";

async function fill(email: string, password: string) {
  const user = userEvent.setup();
  await user.type(screen.getByLabelText(/email/i), email);
  await user.type(screen.getByLabelText(/mật khẩu/i), password);
  await user.keyboard("{Enter}");
}

test("short password shows validation and does not call the API", async () => {
  let called = false;
  server.use(
    http.post("/api/auth/register", () => {
      called = true;
      return HttpResponse.json({ id: "u1", email: "a@b.co" }, { status: 201 });
    }),
  );
  const { router } = renderRoute("/register");
  await fill("a@b.co", "short");
  expect(await screen.findByText(/ít nhất 8 ký tự/i)).toBeInTheDocument();
  expect(called).toBe(false);
  expect(router.state.location.pathname).toBe("/register");
});

test("409 shows already-registered message", async () => {
  server.use(
    http.post("/api/auth/register", () => HttpResponse.json({ detail: "dup" }, { status: 409 })),
  );
  renderRoute("/register");
  await fill("a@b.co", "password1");
  expect(await screen.findByText(/đã được đăng ký/i)).toBeInTheDocument();
});

test("429 shows rate-limit message", async () => {
  server.use(
    http.post("/api/auth/register", () => HttpResponse.json({ detail: "slow" }, { status: 429 })),
  );
  renderRoute("/register");
  await fill("a@b.co", "password1");
  expect(await screen.findByText("Quá nhiều lần thử, vui lòng đợi một lát")).toBeInTheDocument();
});

test("201 success navigates away from /register", async () => {
  server.use(
    http.get("/api/me", () =>
      HttpResponse.json({ id: "u1", email: "a@b.co", pace: "standard", onboarded: true }),
    ),
    http.post("/api/auth/register", () =>
      HttpResponse.json({ id: "u1", email: "a@b.co" }, { status: 201 }),
    ),
  );
  const { router } = renderRoute("/register");
  await fill("a@b.co", "password1");
  await waitFor(() => expect(router.state.location.pathname).toBe("/"));
});

test("links to /login", () => {
  renderRoute("/register");
  expect(screen.getByRole("link", { name: /đăng nhập/i })).toHaveAttribute("href", "/login");
});
