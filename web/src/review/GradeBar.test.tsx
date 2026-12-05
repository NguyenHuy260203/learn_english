import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { GradeBar } from "./GradeBar";

describe("GradeBar", () => {
  it("click Good -> 3 and shows numbers", async () => {
    const onGrade = vi.fn();
    render(<GradeBar onGrade={onGrade} />);
    await userEvent.click(screen.getByRole("button", { name: /Good/ }));
    expect(onGrade).toHaveBeenCalledWith(3);
    expect(screen.getAllByRole("button").map((b) => b.textContent)).toEqual(["Again 1", "Hard 2", "Good 3", "Easy 4"]);
  });
  it("keys 1-4 map to ratings", async () => {
    const onGrade = vi.fn();
    render(<GradeBar onGrade={onGrade} />);
    await userEvent.keyboard("1234");
    expect(onGrade.mock.calls.map((c) => c[0])).toEqual([1, 2, 3, 4]);
  });
});
