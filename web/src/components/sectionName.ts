import type { SectionNode } from "../api/types";

/**
 * Display name for a section: "label — title", dropping either part when
 * blank so a section with an empty title (e.g. common-phrases) never renders
 * a dangling "— ". Same join BookPage.tsx uses for its unit rows.
 */
export function sectionDisplayName(section: SectionNode): string {
  return [section.label, section.title].filter((s) => s && s.trim()).join(" — ");
}
