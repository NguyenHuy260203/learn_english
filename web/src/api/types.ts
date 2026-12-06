export type Pace = "chill" | "standard" | "hardcore";

export interface UserOut {
  id: string;
  email: string;
  pace: string; // Pace values; API types it as string
  onboarded: boolean;
}

export interface CountsOut {
  due_now: number;
  new_remaining_today: number;
  learning: number;
}

export interface GoalOut {
  id: string;
  week_start: string;
  scope_type: string;
  scope_ref: Record<string, unknown>;
  target_new_cards: number;
  achieved_new_cards: number;
  status: string;
  completed_at: string | null;
}

export interface StreakOut {
  current_weeks: number;
  best_weeks: number;
  active: boolean;
}

export interface CurrentStateOut {
  week_start: string;
  goal: GoalOut | null;
  reminder: boolean;
  suggested_target: number;
  points_total: number;
  streak: StreakOut;
}

export interface SectionNode {
  id: string;
  order: number;
  label: string;
  title: string;
  due_count: number;
  new_count: number;
}

export interface BookNode {
  id: string;
  slug: string;
  title: string;
  track: string;
  grouping_label: string | null;
  order: number;
  due_count: number;
  new_count: number;
  sections: SectionNode[];
}

export interface TrackNode {
  track: string;
  books: BookNode[];
}

export interface CatalogOut {
  tracks: TrackNode[];
}

export interface GoalInput {
  scope_type: "book" | "section" | "cardset";
  scope_ref: Record<string, unknown>;
  target_new_cards: number;
}

export interface SectionCardNode {
  card_id: string;
  template: string;
  order: number;
  is_new: boolean;
}

export interface SectionItemNode {
  item_id: string;
  order: number;
  kind: string;
  term: string;
  cards: SectionCardNode[];
}

export interface SectionItemsOut {
  section_id: string;
  items: SectionItemNode[];
}

// --- Plan 07 ---
export interface QueueCard {
  card_id: string;
  item_id: string;
  track: string;
  template: string;
  kind: string;
  term: string;
  is_new: boolean;
  due: string | null;
  payload: Record<string, unknown>;
}

export interface QueueOut {
  cards: QueueCard[];
  due_count: number;
  new_remaining: number;
}

export interface GradeOut {
  card_id: string;
  due: string;
  state: number;
  reps: number;
  lapses: number;
  is_new_introduced: boolean;
}

export interface DictEntry {
  word: string;
  pos: string | null;
  ipa_uk: string | null;
  ipa_us: string | null;
  audio_uk: string | null;
  audio_us: string | null;
  definitions: unknown;
  url: string | null;
}

export interface LookupOut {
  found: boolean;
  query: string;
  matched_via: "exact" | "lemma" | "none";
  entry: DictEntry | null;
  fallback_url: string;
}
