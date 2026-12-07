import { describe, it, expect, vi } from "vitest";
import type { ReactNode } from "react";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { createQueryClient } from "../../api/queryClient";
import { renderWithProviders } from "../../test/utils";
import type { QueueCard } from "../../api/types";
import { CardView } from "../CardView";

const base = { card_id: "c", item_id: "i", track: "t", kind: "collocation", is_new: true, due: null };
const termDef: QueueCard = { ...base, template: "term_def", term: "make progress", payload: { sources: ["Unit 1"], definition_vi: "tiến bộ", example: "", example_source: "", notes: "", cloze_match: true } };
const cloze = (match: boolean): QueueCard => ({ ...base, template: "cloze", term: "make progress", payload: { example: "We make progress daily.", cloze_match: match, definition_vi: "tiến bộ", sources: [] } });
const enVi: QueueCard = { ...base, template: "en_vi", kind: "sentence", term: "x", payload: { english: "Good morning", vietnamese: "Chào buổi sáng" } };
const viEn: QueueCard = { ...enVi, template: "vi_en" };
const sentEnVi: QueueCard = {
  ...base,
  kind: "sentence",
  template: "sent_en_vi",
  term: "a close relationship",
  payload: {
    example: "There is a close relationship between X and Y.",
    example_vi: "Có mối liên hệ chặt chẽ giữa X và Y.",
    example_source: "google:cambridge",
    sources: ["pdf_note"],
    definition_vi: "mối quan hệ mật thiết",
  },
};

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
    const input = screen.getByRole("textbox", { name: "Điền cụm từ" });
    expect(front.textContent).toBe("We  daily.");
    expect(front.firstChild!.textContent).toBe("We ");
    expect(front.lastChild!.textContent).toBe(" daily.");
    expect(input.parentElement).toBe(front);
    expect(front.firstChild!.compareDocumentPosition(input) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(input.compareDocumentPosition(front.lastChild!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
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
    const onGrade = vi.fn();
    renderWithProviders(<CardView card={enVi} onGrade={onGrade} />);
    expect(screen.getByTestId("front")).toHaveTextContent("Good morning");
    await userEvent.type(screen.getByRole("textbox"), "chào buổi sáng{Enter}");
    expect(screen.getByTestId("answer")).toHaveTextContent("Chào buổi sáng");
    expect(screen.getByTestId("hint")).toHaveTextContent("✓ khớp");
    expect(gradeBar()).not.toBeNull();
    await userEvent.click(screen.getByRole("button", { name: /Hard/ }));
    expect(onGrade).toHaveBeenCalledWith(2);
  });

  it("ViEnCard: vietnamese shown; wrong english -> hint with answer", async () => {
    const onGrade = vi.fn();
    renderWithProviders(<CardView card={viEn} onGrade={onGrade} />);
    expect(screen.getByTestId("front")).toHaveTextContent("Chào buổi sáng");
    await userEvent.type(screen.getByRole("textbox"), "Good evening{Enter}");
    expect(screen.getByTestId("answer")).toHaveTextContent("Good morning");
    expect(screen.getByTestId("hint")).toHaveTextContent("chưa khớp — đáp án: Good morning");
    expect(gradeBar()).not.toBeNull();
    await userEvent.click(screen.getByRole("button", { name: /Again/ }));
    expect(onGrade).toHaveBeenCalledWith(1);
  });

  it("CardView: unknown template does not crash", () => {
    renderWithProviders(<CardView card={{ ...termDef, template: "zzz" }} onGrade={vi.fn()} />);
    expect(screen.getByRole("alert")).toBeInTheDocument();
  });

  it("CardView: same-template card swap remounts (no stale reveal/hint)", async () => {
    const A = enVi;
    const B: QueueCard = { ...enVi, card_id: "c2", payload: { english: "Thank you", vietnamese: "Cảm ơn" } };
    const qc = createQueryClient();
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={qc}><MemoryRouter>{children}</MemoryRouter></QueryClientProvider>
    );
    const { rerender } = render(<CardView card={A} onGrade={vi.fn()} />, { wrapper });
    await userEvent.type(screen.getByRole("textbox"), "sai{Enter}");
    expect(screen.getByTestId("hint")).toBeInTheDocument();
    rerender(<CardView card={B} onGrade={vi.fn()} />);
    expect(screen.getByTestId("front")).toHaveTextContent("Thank you");
    expect(screen.queryByTestId("hint")).toBeNull();
    expect(gradeBar()).toBeNull();
    expect(screen.getByRole("textbox")).toHaveValue("");
  });

  it("hint answer is click-lookup text", async () => {
    renderWithProviders(<CardView card={viEn} onGrade={vi.fn()} />);
    await userEvent.type(screen.getByRole("textbox"), "x{Enter}");
    const hint = screen.getByTestId("hint");
    expect(within(hint).getByRole("button", { name: "Good" })).toBeInTheDocument();
  });

  it("TermDefCard: example + example_source on answer side; definition_vi not clickable", async () => {
    const card: QueueCard = {
      ...termDef,
      payload: {
        ...termDef.payload,
        definition_vi: "tiến bộ",
        example: "We make progress daily.",
        example_source: "Unit 1, p.10",
      },
    };
    renderWithProviders(<CardView card={card} onGrade={vi.fn()} />);
    await userEvent.click(screen.getByRole("button", { name: "Hiện đáp án" }));

    const answer = screen.getByTestId("answer");
    expect(answer).toHaveTextContent("tiến bộ");
    // Vietnamese definition: plain text, no lookup buttons.
    expect(within(answer).queryByRole("button", { name: "tiến" })).toBeNull();
    expect(within(answer).queryByRole("button", { name: "bộ" })).toBeNull();
    // English term on front stays clickable.
    expect(screen.getByRole("button", { name: "make" })).toBeInTheDocument();

    expect(screen.getByTestId("example")).toHaveTextContent("We make progress daily.");
    // Bolded term inside the example.
    expect(screen.getByTestId("example")).toContainElement(screen.getByTestId("example-term"));
    expect(screen.getByTestId("example-term")).toHaveTextContent("make progress");

    expect(screen.getByTestId("example-source")).toHaveTextContent("Unit 1, p.10");
  });

  it("TermDefCard: no example in payload -> no example section rendered", async () => {
    renderWithProviders(<CardView card={termDef} onGrade={vi.fn()} />);
    await userEvent.click(screen.getByRole("button", { name: "Hiện đáp án" }));
    expect(screen.queryByTestId("example")).toBeNull();
    expect(screen.queryByTestId("example-source")).toBeNull();
  });

  it("EnViCard: revealed vietnamese not clickable; ViEnCard front vietnamese not clickable", async () => {
    renderWithProviders(<CardView card={enVi} onGrade={vi.fn()} />);
    await userEvent.type(screen.getByRole("textbox"), "chào buổi sáng{Enter}");
    const answer = screen.getByTestId("answer");
    expect(answer).toHaveTextContent("Chào buổi sáng");
    expect(within(answer).queryByRole("button", { name: "Chào" })).toBeNull();
    expect(within(answer).queryByRole("button", { name: "sáng" })).toBeNull();

    // Vietnamese front of ViEnCard: plain text.
    renderWithProviders(<CardView card={viEn} onGrade={vi.fn()} />);
    const front = screen.getByTestId("front");
    expect(front).toHaveTextContent("Chào buổi sáng");
    expect(within(front).queryByRole("button", { name: "Chào" })).toBeNull();
    expect(within(front).queryByRole("button", { name: "sáng" })).toBeNull();
  });

  it("ViEnCard: revealed english is clickable", async () => {
    renderWithProviders(<CardView card={viEn} onGrade={vi.fn()} />);
    await userEvent.type(screen.getByRole("textbox"), "Good evening{Enter}");
    const answer = screen.getByTestId("answer");
    expect(answer).toHaveTextContent("Good morning");
    expect(within(answer).getByRole("button", { name: "Good" })).toBeInTheDocument();
  });

  it("suspend row: hidden before reveal, shown after with helper text; click fires onSuspend", async () => {
    const onSuspend = vi.fn();
    renderWithProviders(<CardView card={termDef} onGrade={vi.fn()} onSuspend={onSuspend} />);
    expect(screen.queryByTestId("know-card")).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Hiện đáp án" }));
    expect(screen.getByTestId("know-card")).toHaveTextContent("Biết rồi");
    expect(screen.getByText("Không ôn lại thẻ này nữa")).toBeInTheDocument();
    await userEvent.click(screen.getByTestId("know-card"));
    expect(onSuspend).toHaveBeenCalledTimes(1);
    // No grade is awarded for suspend.
    expect(screen.getByRole("group", { name: "Chấm điểm" })).toBeInTheDocument();
  });

  it("TypedCard (cloze): suspend row only after reveal, rendered after the GradeBar", async () => {
    const onSuspend = vi.fn();
    renderWithProviders(<CardView card={cloze(true)} onGrade={vi.fn()} onSuspend={onSuspend} />);
    expect(screen.queryByTestId("know-card")).toBeNull();
    await userEvent.type(screen.getByRole("textbox"), "make progress{Enter}");
    expect(screen.getByTestId("know-card")).toBeInTheDocument();
    const group = screen.getByRole("group", { name: "Chấm điểm" });
    expect(group.nextElementSibling).toContainElement(screen.getByTestId("know-card"));
    await userEvent.click(screen.getByTestId("know-card"));
    expect(onSuspend).toHaveBeenCalledTimes(1);
  });

  it("no onSuspend prop -> no suspend row even when revealed", async () => {
    renderWithProviders(<CardView card={termDef} onGrade={vi.fn()} />);
    await userEvent.click(screen.getByRole("button", { name: "Hiện đáp án" }));
    expect(screen.queryByTestId("know-card")).toBeNull();
  });

  it("SentEnViCard: front shows example, not example_vi; reveal -> VI meaning + collocation + source", async () => {
    const onGrade = vi.fn();
    renderWithProviders(<CardView card={sentEnVi} onGrade={onGrade} />);
    const front = screen.getByTestId("front");
    expect(front).toHaveTextContent("There is a close relationship between X and Y.");
    expect(screen.queryByTestId("answer")).toBeNull();
    expect(screen.queryByText("Có mối liên hệ chặt chẽ giữa X và Y.")).toBeNull();
    expect(screen.getByRole("button", { name: "Hiện đáp án" })).toBeInTheDocument();
    expect(gradeBar()).toBeNull();

    await userEvent.click(screen.getByRole("button", { name: "Hiện đáp án" }));
    const answer = screen.getByTestId("answer");
    expect(answer).toHaveTextContent("Có mối liên hệ chặt chẽ giữa X và Y.");
    // Vietnamese meaning: plain text, no lookup buttons.
    expect(within(answer).queryByRole("button", { name: "liên" })).toBeNull();
    // Collocation term: bold + interactive (clickable words), VI meaning right below (plain text).
    const collocation = screen.getByTestId("collocation");
    expect(collocation.tagName).toBe("STRONG");
    expect(collocation).toHaveTextContent("a close relationship");
    expect(within(collocation).getByRole("button", { name: "close" })).toBeInTheDocument();
    const collocationVi = screen.getByTestId("collocation-vi");
    expect(collocationVi).toHaveTextContent("mối quan hệ mật thiết");
    expect(within(collocationVi).queryByRole("button", { name: "mối" })).toBeNull();
    expect(screen.getByTestId("example-source")).toHaveTextContent("google:cambridge");
    expect(screen.getByTestId("sources")).toHaveTextContent("pdf_note");
    expect(gradeBar()).not.toBeNull();
    await userEvent.keyboard("3");
    expect(onGrade).toHaveBeenCalledWith(3);
  });

  it("SentEnViCard: missing example_vi -> reveal does not crash, meaning line hidden", async () => {
    const card: QueueCard = { ...sentEnVi, payload: { ...sentEnVi.payload, example_vi: "" } };
    renderWithProviders(<CardView card={card} onGrade={vi.fn()} />);
    await userEvent.click(screen.getByRole("button", { name: "Hiện đáp án" }));
    expect(screen.getByTestId("front")).toBeInTheDocument();
    expect(screen.getByTestId("collocation")).toHaveTextContent("a close relationship");
    expect(screen.queryByText("Có mối liên hệ chặt chẽ giữa X và Y.")).toBeNull();
  });

  it("SentEnViCard: missing definition_vi -> collocation renders without VI-meaning line", async () => {
    const card: QueueCard = { ...sentEnVi, payload: { ...sentEnVi.payload, definition_vi: "" } };
    renderWithProviders(<CardView card={card} onGrade={vi.fn()} />);
    await userEvent.click(screen.getByRole("button", { name: "Hiện đáp án" }));
    expect(screen.getByTestId("collocation")).toHaveTextContent("a close relationship");
    expect(screen.queryByTestId("collocation-vi")).toBeNull();
  });
});
