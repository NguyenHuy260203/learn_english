import { describe, it, expect, vi } from "vitest";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders } from "../../test/utils";
import type { QueueCard } from "../../api/types";
import { CardView } from "../CardView";

const base = { card_id: "c", item_id: "i", track: "t", kind: "collocation", is_new: true, due: null };
const termDef: QueueCard = { ...base, template: "term_def", term: "make progress", payload: { sources: ["Unit 1"], definition_vi: "tiến bộ", example: "", example_source: "", notes: "", cloze_match: true } };
const cloze = (match: boolean): QueueCard => ({ ...base, template: "cloze", term: "make progress", payload: { example: "We make progress daily.", cloze_match: match, definition_vi: "tiến bộ", sources: [] } });
const enVi: QueueCard = { ...base, template: "en_vi", kind: "sentence", term: "x", payload: { english: "Good morning", vietnamese: "Chào buổi sáng" } };
const viEn: QueueCard = { ...enVi, template: "vi_en" };

const gradeBar = () => screen.queryByRole("group", { name: "Chấm điểm" });

describe("cards", () => {
  it("TermDefCard: term, reveal -> definition + kind + sources + GradeBar", async () => {
    const onGrade = vi.fn();
    renderWithProviders(<CardView card={termDef} onGrade={onGrade} />);
    expect(screen.getByTestId("front")).toHaveTextContent("make progress");
    expect(gradeBar()).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Hiện đáp án" }));
    expect(screen.getByTestId("answer")).toHaveTextContent("tiến bộ");
    expect(screen.getByTestId("kind")).toHaveTextContent("collocation");
    expect(screen.getByTestId("sources")).toHaveTextContent("Unit 1");
    await userEvent.keyboard("4");
    expect(onGrade).toHaveBeenCalledWith(4);
  });

  it("ClozeCard (match): blank between before/after; correct -> ✓ khớp", async () => {
    renderWithProviders(<CardView card={cloze(true)} onGrade={vi.fn()} />);
    const front = screen.getByTestId("front");
    expect(front).toHaveTextContent("We");
    expect(front).toHaveTextContent("daily.");
    expect(front).not.toHaveTextContent("make progress");
    await userEvent.type(screen.getByRole("textbox", { name: "Điền cụm từ" }), "Make Progress{Enter}");
    expect(screen.getByTestId("hint")).toHaveTextContent("✓ khớp");
    expect(screen.getByTestId("answer")).toHaveTextContent("make progress");
    expect(gradeBar()).not.toBeNull();
  });

  it("ClozeCard: wrong answer -> hint, GradeBar still available", async () => {
    const onGrade = vi.fn();
    renderWithProviders(<CardView card={cloze(true)} onGrade={onGrade} />);
    await userEvent.type(screen.getByRole("textbox"), "nope");
    await userEvent.click(screen.getByRole("button", { name: "Kiểm tra" }));
    expect(screen.getByTestId("hint")).toHaveTextContent("chưa khớp — đáp án: make progress");
    await userEvent.click(screen.getByRole("button", { name: /Easy/ }));
    expect(onGrade).toHaveBeenCalledWith(4);
  });

  it("ClozeCard (no match): example plain + labeled input", async () => {
    renderWithProviders(<CardView card={cloze(false)} onGrade={vi.fn()} />);
    expect(screen.getByTestId("front")).toHaveTextContent("We make progress daily.");
    expect(screen.getAllByRole("textbox")).toHaveLength(1);
    expect(screen.getByRole("textbox", { name: "Điền cụm từ" })).toBeInTheDocument();
  });

  it("EnViCard: english shown; reveal vietnamese + hint; GradeBar", async () => {
    renderWithProviders(<CardView card={enVi} onGrade={vi.fn()} />);
    expect(screen.getByTestId("front")).toHaveTextContent("Good morning");
    await userEvent.type(screen.getByRole("textbox"), "chào buổi sáng{Enter}");
    expect(screen.getByTestId("answer")).toHaveTextContent("Chào buổi sáng");
    expect(screen.getByTestId("hint")).toHaveTextContent("✓ khớp");
    expect(gradeBar()).not.toBeNull();
  });

  it("ViEnCard: vietnamese shown; wrong english -> hint with answer", async () => {
    renderWithProviders(<CardView card={viEn} onGrade={vi.fn()} />);
    expect(screen.getByTestId("front")).toHaveTextContent("Chào buổi sáng");
    await userEvent.type(screen.getByRole("textbox"), "Good evening{Enter}");
    expect(screen.getByTestId("answer")).toHaveTextContent("Good morning");
    expect(screen.getByTestId("hint")).toHaveTextContent("chưa khớp — đáp án: Good morning");
    expect(gradeBar()).not.toBeNull();
  });

  it("CardView: unknown template does not crash", () => {
    renderWithProviders(<CardView card={{ ...termDef, template: "zzz" }} onGrade={vi.fn()} />);
    expect(screen.getByRole("alert")).toBeInTheDocument();
  });
});
