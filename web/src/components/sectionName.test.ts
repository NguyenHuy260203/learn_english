import { sectionDisplayName } from "./sectionName";
import type { SectionNode } from "../api/types";

const sec = (over: Partial<SectionNode> = {}): SectionNode => ({
  id: "s1",
  order: 1,
  label: "Unit 1",
  title: "Education",
  due_count: 0,
  new_count: 0,
  total_cards: 0,
  done_cards: 0,
  ...over,
});

test("joins label and title with an em-dash", () => {
  expect(sectionDisplayName(sec())).toBe("Unit 1 — Education");
});

test("drops an empty title instead of leaving a dangling em-dash", () => {
  expect(sectionDisplayName(sec({ title: "" }))).toBe("Unit 1");
  expect(sectionDisplayName(sec({ title: "   " }))).toBe("Unit 1");
});

test("drops an empty label", () => {
  expect(sectionDisplayName(sec({ label: "", title: "Education" }))).toBe("Education");
});

test("both empty yields an empty string", () => {
  expect(sectionDisplayName(sec({ label: "", title: "" }))).toBe("");
});
