import { screen } from "@testing-library/react";
import App from "./App";
import { renderWithProviders } from "./test/utils";

// renders App and finds the app name heading
test("App renders its name", () => {
  renderWithProviders(<App />);
  expect(screen.getByRole("heading", { name: /IELTS Phrase Trainer/i })).toBeInTheDocument();
});
