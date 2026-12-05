import { describe, it, expect, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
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
  it("ignores key-repeat (held key fires once)", () => {
    const onGrade = vi.fn();
    render(<GradeBar onGrade={onGrade} />);
    fireEvent.keyDown(window, { key: "3" });
    fireEvent.keyDown(window, { key: "3", repeat: true });
    fireEvent.keyDown(window, { key: "3", repeat: true });
    expect(onGrade).toHaveBeenCalledTimes(1);
  });
  it("ignores 1-4 typed inside an input", async () => {
    const onGrade = vi.fn();
    render(<><input aria-label="x" /><GradeBar onGrade={onGrade} /></>);
    await userEvent.type(screen.getByRole("textbox"), "1234");
    expect(onGrade).not.toHaveBeenCalled();
  });
  it("ignores modifier combos", () => {
    const onGrade = vi.fn();
    render(<GradeBar onGrade={onGrade} />);
    fireEvent.keyDown(window, { key: "3", ctrlKey: true });
    fireEvent.keyDown(window, { key: "3", metaKey: true });
    fireEvent.keyDown(window, { key: "3", altKey: true });
    expect(onGrade).not.toHaveBeenCalled();
  });
});
