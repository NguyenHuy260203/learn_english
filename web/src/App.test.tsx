import { screen } from "@testing-library/react";
import { renderRoute } from "./test/utils";

// App now mounts the router; the superseded bare-heading smoke test checks the route table at /login.
test("route table renders the Login screen at /login", () => {
  renderRoute("/login");
  expect(screen.getByRole("heading", { name: /đăng nhập/i })).toBeInTheDocument();
});
