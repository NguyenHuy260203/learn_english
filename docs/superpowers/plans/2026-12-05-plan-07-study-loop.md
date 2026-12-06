# Plan 07 — Study Loop (review session + dictionary popover) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A learner can open a review session (mixed-due or scoped to a book/section), be shown one card at a time by template, recall it (recognition for `term_def`; type-to-recall for `cloze`/`en_vi`/`vi_en`), self-grade 1–4 by keyboard, advance optimistically, and click any word to get its Oxford dictionary entry — with the backend guaranteeing the two sibling cards of an item never appear in the same session.

**Architecture:** Extends the Plan 06 `web/` SPA. New TanStack Query hooks (`useQueue`, `useGrade`, `useLookup`) over the existing `/api/review/queue`, `/api/review/grade`, `/api/dictionary/lookup`. Pure utilities for answer-tolerance and cloze splitting. Per-template card renderers compose a word-clickable text wrapper (dictionary popover) and a shared grade bar. A session page drives the queue: fetch once, render current card, grade → advance. One backend change: `build_queue` returns at most one card per item (sibling exclusion), which the spec requires but the current builder lacks.

**Tech Stack:** Same as Plan 06 (React 18 + Vite + TS + Tailwind, TanStack Query v5, React Router v6, Vitest + RTL + MSW). Backend: FastAPI + SQLAlchemy 2.0, existing pytest harness. Oxford audio plays directly from the CDN URLs in the dictionary entry.

**Spec:** `docs/superpowers/specs/2026-12-05-ielts-phrase-trainer-design.md` — §7 card templates + sibling scheduling, §9 dictionary lookup + cloze bolding, §10 review-session flow. This plan implements the **study-loop** part of §10; weekly-goal *creation*, hand-pick cardset, and profile/stats are Plan 08.

## Global Constraints

- **Stack locked**, same-origin cookie auth (relative `/api`, `credentials:"include"`), keyboard-first — carried from Plan 06.
- **FSRS grade is the manual self-rating 1–4** (`rating` in `POST /api/review/grade`). The typed answer is checked only to show the learner a hint; it never sets or biases the rating, and grading is always available regardless of the typed result.
- **Sibling exclusion:** `build_queue` returns **at most one card per item** in a single queue response (the session loads the whole queue in one request, so one-card-per-response === "never both siblings in one session"). Prefer a due card over a new one; among new, the lower `Card.order`.
- **Cloze is case-insensitive and never breaks:** blank/bold the `term` as a case-insensitive substring of the example; when `payload.cloze_match` is false or the term isn't found verbatim, render the example plain and still prompt for the term — no empty/broken blank.
- **Tolerance match** (hint only): compare normalized strings = casefold + trim + collapse internal whitespace + strip leading/trailing punctuation. **Keep Vietnamese diacritics** (they are meaning-bearing).
- **Audio** plays directly from `entry.audio_uk`/`entry.audio_us` (Oxford CDN); when a URL is null, hide that play button (no broken control). In tests, do not rely on real audio playback.
- **Dictionary fallback:** a word absent from `Dictionary` → the popover shows a link to `lookup.fallback_url` (opens Oxford in a new tab), not an error.
- **Tests:** frontend Vitest + RTL + MSW (no real network/audio); backend pytest run from `api/` with `../.venv/Scripts/python -m pytest`. Stage only each task's files; never `git add -A` (keep the `pdf_vocabulary` gitlink unstaged).

## API contract (consumed; all live)

- `GET /api/review/queue?book=&section=&limit=` → `QueueOut {cards: QueueCard[], due_count, new_remaining}`. `QueueCard {card_id,item_id,track,template,kind,term,is_new,due,payload}`. Templates + payloads:
  - `term_def` (track collocation): front `term`; back `payload.definition_vi` + `kind` + `payload.sources`. Recognition — reveal then self-rate, no typing.
  - `cloze` (collocation): `payload.example` with `term` blanked; type the term; `payload.cloze_match: bool`.
  - `en_vi` (sentence): show `payload.english`; type Vietnamese (`payload.vietnamese`).
  - `vi_en` (sentence): show `payload.vietnamese`; type English (`payload.english`).
- `POST /api/review/grade` `{card_id, rating:1|2|3|4, duration_ms?}` → `GradeOut`. (Grading one card does not re-order the already-loaded queue.)
- `GET /api/dictionary/lookup?q=<word>` → `LookupOut {found, query, matched_via, entry: DictEntry|null, fallback_url}`. `DictEntry {word,pos,ipa_uk,ipa_us,audio_uk,audio_us,definitions,url}`.

## Review Focus

- **Cloze term not verbatim in example** (`cloze_match:false`) → example renders plain, term still prompted, no broken blank. → Task 3 (util) + Task 5 (ClozeCard).
- **Clicked word absent from Dictionary** → popover shows the Oxford `fallback_url` link, not an error. → Task 4.
- **Grade mutation fails mid-session** → optimistic advance keeps the learner's place, shows a non-blocking notice, never crashes or double-counts. → Task 6.
- **Empty queue / all cards done** → friendly done/empty state with a way home, not a blank screen. → Task 6.
- **Null audio URL** (`audio_uk` or `audio_us` null) → that play button is hidden, not rendered broken. → Task 4.
- **Vietnamese answer differing only by diacritics/case** → hint may say "chưa khớp" but the 1–4 grade bar is always available (typed result never blocks grading). → Task 3 + Task 5.

## File Structure

**Backend (Task 1):** modify `api/app/review/queue.py` (one-card-per-item); tests `api/tests/test_queue_siblings.py`.

**Frontend (`web/`, Tasks 2–6):**
- `src/api/hooks.ts` (extend: `useQueue`, `useGrade`, `useLookup`).
- `src/review/tolerance.ts`, `src/review/cloze.ts` (pure utils) + tests.
- `src/dictionary/WordPopover.tsx`, `src/dictionary/ClickableText.tsx` + tests.
- `src/review/cards/TermDefCard.tsx`, `ClozeCard.tsx`, `EnViCard.tsx`, `ViEnCard.tsx`, `CardView.tsx`, `GradeBar.tsx` + tests.
- `src/pages/Review.tsx` (replaces `ReviewPlaceholder`), modify `src/router.tsx`.

---

## Task 1: Backend — sibling exclusion in the queue

`build_queue` must return at most one card per item so an item's two siblings never share a session.

**Files:**
- Modify: `api/app/review/queue.py`
- Test: `api/tests/test_queue_siblings.py`

**Interfaces:**
- Consumes: existing `build_queue(db, user, now, *, book_slug, section_id, limit)` and its models.
- Produces: same signature + `QueueOut`, with the invariant **no two cards in `cards` share an `item_id`**. Selection rule: for each item with at least one eligible card, include exactly one — prefer a due card (earliest `Review.due`) over a new card; if only new cards, the one with the lower `Card.order`. `due_count`/`new_remaining` keep their current meaning (uncapped due total; remaining new budget) — only the returned `cards` list is de-duplicated per item. New cards still fill the page after due, bounded by budget and the page cap.

- [ ] **Step 1: Write failing tests** in `api/tests/test_queue_siblings.py`

```python
# test_both_new_siblings_not_in_same_queue:
#   seed one sentence item with 2 new cards (en_vi, vi_en), budget >= 2, no reviews.
#   GET /api/review/queue -> exactly ONE card for that item_id (not both).
# test_prefers_due_sibling_over_new:
#   item with sibling A having a past-due Review and sibling B new.
#   queue -> the due sibling A is the one returned for that item (not B), is_new False.
# test_two_due_siblings_only_one_returned:
#   both siblings have past-due Reviews. queue -> exactly one card for that item_id.
# test_distinct_items_both_appear:
#   two different items each with new cards -> both items represented (one card each),
#   proving the de-dup is per item, not global.
# test_due_count_still_counts_all_due_cards:
#   an item with two due siblings contributes 2 to due_count (the uncapped total),
#   even though only 1 card is returned in `cards`.
```
Use the existing queue/review test harness patterns (`_register`, seeding Book/Section/Item/Card/Review via `db_session`).

- [ ] **Step 2: Run, verify fail** — `cd api && ../.venv/Scripts/python -m pytest tests/test_queue_siblings.py -v` → FAIL (both siblings currently returned).

- [ ] **Step 3: Implement** the per-item de-dup in `build_queue` (`api/app/review/queue.py`). Assemble due then new as today, but collapse to one card per `item_id` with the preference rule above; keep `due_count` computed from the existing uncapped count query (do not change its semantics). Keep the new-budget and page-cap logic. Mind ordering so the kept card is deterministic.

- [ ] **Step 4: Run, verify pass**, then the full backend suite — `cd api && ../.venv/Scripts/python -m pytest -q` → green (no regression in existing queue/review tests; if an existing test assumed both siblings, that's a real behavior change — update it and note it in the report).

- [ ] **Step 5: Commit**

```bash
git add api/app/review/queue.py api/tests/test_queue_siblings.py
git commit -m "feat: queue returns at most one card per item (sibling exclusion)"
```

---

## Task 2: Frontend — queue / grade / lookup hooks

**Files:** modify `web/src/api/hooks.ts`; tests `web/src/api/hooks.review.test.tsx`.

**Interfaces:**
- Consumes: `apiFetch`, types (`QueueOut`, `GradeOut`, `LookupOut`) from the Plan 06 api layer; `queryClient`.
- Produces:
  - `useQueue(params: {book?: string; section?: string; limit?: number})` → query key `["queue", params]`, calls `GET /api/review/queue` with the query string (omit empty params). `staleTime: Infinity` (a session's queue is fetched once; refetch is explicit on reload/remount).
  - `useGrade()` → mutation calling `POST /api/review/grade` with `{card_id, rating, duration_ms?}`. Non-blocking/optimistic usage is the page's concern; on success, invalidate `["counts"]`, `["catalog"]`, `["goal","current"]` so Home reflects progress (fire-and-forget; do not block the session). Does NOT mutate the `["queue", ...]` cache.
  - `useLookup(word: string | null)` → lazy query key `["lookup", word]`, `enabled: !!word`, calls `GET /api/dictionary/lookup?q=<word>`; returns `LookupOut`. `staleTime` long (dictionary is static).

- [ ] **Step 1: Write failing tests** `web/src/api/hooks.review.test.tsx` (renderWithProviders + probe, MSW):
```tsx
// useQueue fetches /api/review/queue and returns the mocked QueueOut; includes
//   book/section in the request URL when provided.
// useGrade posts {card_id,rating} and resolves; a spy/handler confirms the body.
// useLookup is disabled when word is null (no request), and fetches when a word is set.
```
- [ ] **Step 2: Run, verify fail** (`npm test src/api/hooks.review`).
- [ ] **Step 3: Implement** the three hooks in `hooks.ts`.
- [ ] **Step 4: Run, verify pass**; full suite + build green.
- [ ] **Step 5: Commit**
```bash
git add web/src/api/hooks.ts web/src/api/hooks.review.test.tsx
git commit -m "feat(web): useQueue, useGrade, useLookup hooks"
```

---

## Task 3: Frontend — tolerance + cloze utilities (pure)

**Files:** `web/src/review/tolerance.ts`, `web/src/review/cloze.ts`; tests `tolerance.test.ts`, `cloze.test.ts`.

**Interfaces (pure, no React):**
- `normalizeAnswer(s: string): string` — casefold (`toLowerCase`), trim, collapse internal whitespace to single spaces, strip leading/trailing punctuation. Keeps diacritics and internal letters.
- `isAcceptable(typed: string, expected: string): boolean` — `normalizeAnswer(typed) === normalizeAnswer(expected)` (empty typed → false).
- `splitCloze(example: string, term: string, clozeMatch: boolean): { before: string; match: string; after: string } | null` — when `clozeMatch` and a case-insensitive occurrence of `term` exists in `example`, return the three segments around the FIRST occurrence (`match` is the original-cased substring from `example`); otherwise return `null` (caller renders plain).

- [ ] **Step 1: Write failing tests**
```ts
// normalizeAnswer: "  Hello, World!  " -> "hello, world" edges stripped? define:
//   strips leading/trailing punctuation+space -> "hello, world"; collapses "a   b"->"a b";
//   casefolds; keeps Vietnamese "Điều" -> "điều".
// isAcceptable: exact, case/space/trailing-punctuation differences -> true;
//   different diacritics ("dieu" vs "điều") -> false; empty typed -> false.
// splitCloze: term present (any case) -> correct before/match/after around first hit;
//   clozeMatch false -> null; term absent though clozeMatch true -> null;
//   term at start and at end positions handled.
```
- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** both modules.
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit**
```bash
git add web/src/review/tolerance.ts web/src/review/cloze.ts web/src/review/tolerance.test.ts web/src/review/cloze.test.ts
git commit -m "feat(web): answer-tolerance and cloze-split utilities"
```

---

## Task 4: Frontend — dictionary click-word popover

**Files:** `web/src/dictionary/WordPopover.tsx`, `web/src/dictionary/ClickableText.tsx`; tests `WordPopover.test.tsx`, `ClickableText.test.tsx`.

**Interfaces:**
- Consumes: `useLookup` (Task 2).
- Produces:
  - `ClickableText({ text, className? })` — renders `text` with each word wrapped in a focusable `<button>`-like element (keyboard-activatable); clicking/activating a word opens a `WordPopover` for that word (strip surrounding punctuation from the clicked token before lookup). Whitespace/punctuation between words is preserved as plain text. Only one popover open at a time.
  - `WordPopover({ word, anchor/onClose })` — calls `useLookup(word)`; loading → small spinner; `found` → show `entry.definitions` (render defensively — the shape may be a list or object; show the strings it contains), `entry.pos`, `ipa_uk`/`ipa_us`, and a UK and/or US **play** button for each non-null `audio_uk`/`audio_us` (hide the button when its URL is null); `!found` → a link to `fallback_url` (`target="_blank" rel="noopener"`, labeled e.g. "Tra trên Oxford"). Close on Esc and outside click. Audio plays via `new Audio(url).play()` behind a tiny `playAudio(url)` helper so tests can spy on it (do not call real playback in tests).

- [ ] **Step 1: Write failing tests**
```tsx
// ClickableText: renders the words as activatable elements; clicking a word opens the popover
//   for that word (lookup is requested with the punctuation-stripped word).
// WordPopover found (MSW lookup found with entry + audio_uk, audio_us=null):
//   shows a definition and IPA; shows a UK play button, hides the US play button;
//   clicking UK play calls the injected playAudio with audio_uk.
// WordPopover not found (MSW found:false, fallback_url set):
//   shows a link whose href === fallback_url, opens in a new tab.
// Esc closes the popover.
```
- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** both components + the `playAudio` helper (inject or module-mock seam).
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit**
```bash
git add web/src/dictionary web/src/dictionary/WordPopover.test.tsx web/src/dictionary/ClickableText.test.tsx
git commit -m "feat(web): click-a-word dictionary popover with Oxford audio + fallback"
```

---

## Task 5: Frontend — per-template card renderers + grade bar

**Files:** `web/src/review/GradeBar.tsx`, `web/src/review/cards/TermDefCard.tsx`, `ClozeCard.tsx`, `EnViCard.tsx`, `ViEnCard.tsx`, `web/src/review/CardView.tsx`; tests colocated.

**Interfaces:**
- Consumes: `splitCloze`, `isAcceptable` (Task 3); `ClickableText` (Task 4); `QueueCard` type.
- Produces:
  - `GradeBar({ onGrade })` — four buttons Again/Hard/Good/Easy mapped to ratings 1/2/3/4, with visible keys; `onGrade(rating: 1|2|3|4)`. Keyboard 1–4 trigger the ratings (only active once the card is revealed — the parent controls when GradeBar is shown).
  - Each card component takes `{ card: QueueCard; onGrade(rating) }` and manages its own reveal/typing locally:
    - **TermDefCard**: front shows `term` (ClickableText); reveal → shows `definition_vi` (ClickableText), `kind`, `sources`; then GradeBar.
    - **ClozeCard**: uses `splitCloze(example, term, cloze_match)`; if segments → show `before [input] after` with the blank as an input; else show the example plain (ClickableText) + a labeled input. Submit (Enter) reveals the full example with the term shown (ClickableText) + a hint (`isAcceptable(typed, term)` → "✓ khớp" / "chưa khớp — đáp án: {term}"); then GradeBar.
    - **EnViCard**: front `payload.english` (ClickableText) + input; reveal → `payload.vietnamese` + hint vs `vietnamese`; then GradeBar.
    - **ViEnCard**: front `payload.vietnamese` + input; reveal → `payload.english` (ClickableText) + hint vs `english`; then GradeBar.
  - `CardView({ card, onGrade })` — dispatches on `card.template` to the right card component; throws/renders a safe fallback for an unknown template (shouldn't happen).
- The typed hint NEVER gates GradeBar: once revealed, all four ratings are available whatever the hint says.

- [ ] **Step 1: Write failing tests** (one per card + CardView + GradeBar):
```tsx
// GradeBar: clicking "Good" calls onGrade(3); pressing "3" calls onGrade(3).
// TermDefCard: shows term; after reveal shows definition and a visible GradeBar.
// ClozeCard (cloze_match true): renders before/after around a blank input; typing the
//   term + Enter reveals and shows "✓ khớp"; a wrong entry shows "chưa khớp — đáp án".
// ClozeCard (cloze_match false): renders the example plain with an input, no broken blank.
// EnViCard: shows english, type vietnamese, reveal shows vietnamese + hint; GradeBar present.
// ViEnCard: mirror.
// CardView: routes template -> the matching card.
```
- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** the components.
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit**
```bash
git add web/src/review/GradeBar.tsx web/src/review/cards web/src/review/CardView.tsx
git commit -m "feat(web): per-template card renderers + 1-4 grade bar"
```

---

## Task 6: Frontend — review session page

**Files:** `web/src/pages/Review.tsx` (replaces the `ReviewPlaceholder` usage), modify `web/src/router.tsx`; test `Review.test.tsx`.

**Interfaces:**
- Consumes: `useQueue`, `useGrade` (Task 2); `CardView` (Task 5); route `/review`.
- Produces: the `/review` page. Reads `book`/`section` from the query string (`useSearchParams`) → `useQueue({book,section})`. Local `index` state over the fetched `cards`. Renders `CardView` for `cards[index]`; a progress indicator ("{index+1}/{cards.length}") and the `due_count`. On grade: call `useGrade().mutate({card_id, rating})` (fire-and-forget, non-blocking) and advance `index` immediately (optimistic). When a grade mutation errors, show a small non-blocking notice ("Chưa lưu được điểm — sẽ thử lại", or similar) but keep the session moving; do not roll back the position. When `index >= cards.length` → a "done" screen ("Đã ôn xong N thẻ") with a link to `/`. Empty queue (`cards.length === 0`) → "Không có thẻ để ôn" + link to `/`. Loading → placeholder; error → a message with a retry/home link (not a white screen). Resume: on mount the queue is fetched fresh, so cards already graded in a prior session (now not due / no longer new) are absent — no extra checkpoint state.
- Wire into `router.tsx`: `/review` → `<Review/>` (still inside `RequireAuth`), removing the placeholder element.

- [ ] **Step 1: Write failing tests** `Review.test.tsx` (via `renderRoute("/review")` or `/review?...`, MSW mocks `/api/me` onboarded + `/api/review/queue` + `/api/review/grade`):
```tsx
// loads the queue and shows the first card + progress "1/N".
// grading the first card (click Good / press 3) advances to the second card (progress "2/N")
//   and posts the grade (handler asserts body card_id+rating).
// grading the last card shows the done screen with a link to "/".
// empty queue (cards:[]) shows the empty state, link to "/".
// book/section query params are forwarded to the queue request.
// a grade handler returning 500 still advances and shows a non-blocking notice (no crash).
```
- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** `Review.tsx`; wire the route.
- [ ] **Step 4: Run, verify pass**, then full web suite + build — `cd web && npm test && npm run build` → green.
- [ ] **Step 5: Commit**
```bash
git add web/src/pages/Review.tsx web/src/router.tsx web/src/pages/Review.test.tsx
git commit -m "feat(web): review session page (queue, grade, optimistic advance, resume)"
```

---

## Notes for the executor

- **Out of scope (Plan 08):** weekly-goal *creation* form + scope/hand-pick cardset picker + the backend section-items listing it needs; profile/stats page + editable-pace UI. The Home goal card (Plan 06) stays read-only.
- **Out of scope (Plan 09):** docker `web` container, nginx `/api` proxy, PWA offline polish, perf hardening, and the deferred Plan-06 items (catalog `GROUP BY` rewrite, 192/512 PWA PNG icons, `npm audit`).
- **Builder calls already made:** manual-only 1–4 grading (typed result is a hint); sibling exclusion = one card per item per queue response; resume = refetch on mount; tolerance keeps diacritics; audio via `new Audio(url)` behind a spy-able `playAudio` seam.
