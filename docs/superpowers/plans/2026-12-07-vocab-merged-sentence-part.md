# Vocab-merged 2 Parts (collocation + sentence) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Sách `vocab-merged` có thêm phần học theo câu: mỗi item 3 thẻ (2 cũ + `sent_en_vi`), queue filter theo nhóm thẻ, BookPage hiển thị 2 khối phần với progress riêng.

**Architecture:** Không đổi schema DB. Thêm constant `CARD_GROUPS` (template→group) ở backend; importer thêm card `sent_en_vi` + payload `example_vi`; `/review/queue` nhận `?group=`; catalog trả breakdown `groups` per Section/Book. FE thêm `SentEnViCard`, BookPage render theo số nhóm có thẻ, `useQueue`/`Review` truyền `group`.

**Tech Stack:** FastAPI async + SQLAlchemy 2.0 (api/), React + Vite + TS + Tailwind + vitest (web/), pytest + Postgres docker `ielts-test-pg` (port 55432).

**Spec:** `docs/superpowers/specs/2026-12-07-vocab-merged-sentence-part-design.md`

## Global Constraints

- pytest PHẢI chạy từ `api/`: `../.venv/Scripts/python.exe -m pytest` (chạy từ root làm pydantic load `.env` → test 401 hàng loạt). DB test: `docker start ielts-test-pg` nếu ConnectionRefusedError [WinError 1225].
- Vitest/build: `cd web && npm run test -- --run` / `npm run build`.
- Item/Card id deterministic từ natural key; re-import = UPSERT, KHÔNG delete (FSRS history gắn `card_id`).
- Không migration, không đổi schema, không đụng code goals, không đụng `/review/counts`.
- Baseline hiện tại: API 264 passed, web 144 passed. Cả 2 suite + build phải xanh ở cuối.
- Frontend theo skill `ui-ux-pro-max` (đã apply: max-w-prose cho câu dài, contrast, aria progressbar giữ pattern hiện có).
- Không commit `.bak`, không commit `.env`.

## Review Focus

1. Re-import phải giữ nguyên card_id cũ (`term_def`, `cloze`) — sai = mất FSRS history. Test: Task 2 test idempotent mở rộng.
2. `group` sai giá trị (vd `?group=bogus`) → 422, không crash. Test: Task 3.
3. Suspended card phải excluded khỏi breakdown groups như counter hiện có. Test: Task 4.
4. Sách 1 nhóm (common-phrases) FE không đổi hình dạng. Test: Task 7.
5. Thẻ `sent_en_vi` khi `example_vi` rỗng/không khớp — render không vỡ (text rỗng → dòng ẩn; term vẫn hiện). Test: Task 6.

---

### Task 1: Backend `CARD_GROUPS` constant

**Files:**
- Create: `api/app/catalog/groups.py`
- Test: `api/tests/test_groups.py`

**Interfaces:**
- Produces: `CARD_GROUPS: dict[str, tuple[str, ...]]` — `{"collocation": ("term_def", "cloze"), "sentence": ("sent_en_vi", "en_vi", "vi_en")}`; và helper `group_of(template: str) -> str | None` (trả None cho template lạ, vd "term" trong test seed).

- [ ] **Step 1: Write the failing test** — `api/tests/test_groups.py`:

```python
from app.catalog.groups import CARD_GROUPS, group_of


def test_card_groups_mapping():
    assert CARD_GROUPS == {
        "collocation": ("term_def", "cloze"),
        "sentence": ("sent_en_vi", "en_vi", "vi_en"),
    }


def test_group_of_known_and_unknown():
    assert group_of("term_def") == "collocation"
    assert group_of("sent_en_vi") == "sentence"
    assert group_of("zzz") is None
```

- [ ] **Step 2: Run to verify fail** — `cd api && ../.venv/Scripts/python.exe -m pytest tests/test_groups.py -v` → FAIL (ModuleNotFoundError).
- [ ] **Step 3: Implement** `api/app/catalog/groups.py` với `CARD_GROUPS` (dict trên, verbatim) và `group_of` (reverse lookup).
- [ ] **Step 4: Run to verify pass** (lệnh như Step 2) → 2 passed.
- [ ] **Step 5: Commit** — `git add api/app/catalog/groups.py api/tests/test_groups.py && git commit -m "feat: CARD_GROUPS template-to-group mapping"`

### Task 2: Importer vocab-merged — 3rd card + `example_vi`

**Files:**
- Modify: `api/app/importers/collocation_merged.py` (payload dict + cards list)
- Modify: `api/tests/test_importer_collocation.py`
- Modify: `api/tests/test_import_idempotent.py` (mở rộng case vocab-merged nếu nó cover importer này — đọc trước; nếu chưa, thêm test mới trong file collocation)
- Modify: `CLAUDE.md` (doc dirty sẵn: unit "12"→"25" + dòng skill ui-ux-pro-max — commit kèm)

**Interfaces:**
- Produces: item payload có thêm key `"example_vi": str`; cards = `[ParsedCard("term_def", 0), ParsedCard("cloze", 1), ParsedCard("sent_en_vi", 2)]`.

- [ ] **Step 1: Write the failing tests** — sửa `test_two_cards_per_item` thành:
  - `test_three_cards_per_item`: `{c.template for c in it.cards} == {"term_def", "cloze", "sent_en_vi"}`, `len == 3`, orders `[0, 1, 2]` theo thứ tự đó.
  - `test_payload_has_example_vi`: mọi item có `"example_vi"` non-empty string.
- [ ] **Step 2: Run to verify fail** — `../.venv/Scripts/python.exe -m pytest tests/test_importer_collocation.py -v` → FAIL.
- [ ] **Step 3: Implement** trong `collocation_merged.py`: thêm `"example_vi": it["example_vi"]` vào payload; thêm `ParsedCard("sent_en_vi", 2)` vào cards. KHÔNG đổi gì khác (slug, section, order giữ nguyên).
- [ ] **Step 4: Run to verify pass** + chạy idempotent test: `../.venv/Scripts/python.exe -m pytest tests/test_importer_collocation.py tests/test_import_idempotent.py -v` → tất cả PASS.
- [ ] **Step 5: Commit** — `git add api/app/importers/collocation_merged.py api/tests/test_importer_collocation.py api/tests/test_import_idempotent.py CLAUDE.md && git commit -m "feat: vocab-merged sentence card (sent_en_vi) + example_vi payload"`

### Task 3: Queue `?group=` param

**Files:**
- Modify: `api/app/api/review.py` (get_queue), `api/app/review/queue.py` (build_queue signature + filter)
- Test: `api/tests/test_queue.py`

**Interfaces:**
- Consumes: `CARD_GROUPS`, `group_of` (Task 1).
- Produces: `build_queue(db, user, now, *, book_slug=None, section_id=None, group=None, limit=None) -> QueueOut`; endpoint `GET /api/review/queue?group=<key>`; `group` không thuộc `CARD_GROUPS` → `HTTPException(422)`.

- [ ] **Step 1: Write the failing tests** — trong `test_queue.py` (dùng helper `_seed_book`, nhưng seed template khác nhau: viết helper mới `_seed_book_templates(db, n_items, templates)` tạo mỗi item các card theo list template):

```python
async def test_queue_group_filter(client, db_session):
    book, _, _ = await _seed_book_templates(db_session, 2, ["term_def", "sent_en_vi"])
    await _register(client)
    r = await client.get(f"/api/review/queue?book={book.slug}&group=sentence")
    assert r.status_code == 200
    cards = r.json()["cards"]
    assert len(cards) == 2
    assert all(c["template"] == "sent_en_vi" for c in cards)


async def test_queue_no_group_returns_all_templates(client, db_session):
    book, _, _ = await _seed_book_templates(db_session, 1, ["term_def", "cloze", "sent_en_vi"])
    await _register(client)
    r = await client.get(f"/api/review/queue?book={book.slug}")
    assert len(r.json()["cards"]) == 3


async def test_queue_group_invalid_returns_422(client, db_session):
    await _seed_book_templates(db_session, 1, ["term_def"])
    await _register(client)
    r = await client.get("/api/review/queue?group=bogus")
    assert r.status_code == 422
```

- [ ] **Step 2: Run to verify fail** — `../.venv/Scripts/python.exe -m pytest tests/test_queue.py -v` → 3 test mới FAIL.
- [ ] **Step 3: Implement** — `queue.py`: thêm kwarg `group: str | None = None`; validate trong endpoint `review.py` (`group not in CARD_GROUPS` → 422); trong `scoped()` thêm `stmt = stmt.where(Card.template.in_(CARD_GROUPS[group]))` khi `group is not None`.
- [ ] **Step 4: Run to verify pass** + full queue suite `tests/test_queue.py tests/test_queue_siblings.py` → PASS (không test cũ vỡ).
- [ ] **Step 5: Commit** — `git commit -m "feat: review queue group filter (?group=collocation|sentence)"`

### Task 4: Catalog groups breakdown

**Files:**
- Modify: `api/app/schemas/catalog.py` (thêm `GroupCounts`), `api/app/catalog/service.py` (build_catalog)
- Test: `api/tests/test_catalog.py` (hoặc file mới `test_catalog_groups.py` nếu test_catalog.py dài — chọn 1, khuyến nghị file mới)

**Interfaces:**
- Consumes: `group_of` (Task 1).
- Produces: schema `GroupCounts(total_cards: int, done_cards: int, due_count: int, new_count: int)`; `SectionNode.groups: dict[str, GroupCounts]`, `BookNode.groups: dict[str, GroupCounts]` (chỉ chứa nhóm có ≥1 card, aggregation book = sum sections).

- [ ] **Step 1: Write the failing tests** — seed theo pattern `_seed_book` của test_queue.py nhưng template ["term_def", "sent_en_vi"] × 2 item; grade 1 card `term_def` cho user (dùng `POST /api/review/grade` qua client hoặc insert Review row trực tiếp: `Review(user_id, card_id, due=now, state=State.Review.value, stability=1, difficulty=5, reps=1, lapses=0)`); suspend 1 card `sent_en_vi` (insert Review với `suspended=True`) → `GET /api/catalog`:
  - `groups` của section có đúng `{"collocation": {...}, "sentence": {...}}`;
  - collocation: total=2, done=1 (card đã grade); sentence: total=1 (suspended excluded), done=0;
  - BookNode.groups = sum của sections;
  - Sách chỉ có template "term" (template lạ) → `groups == {}`.
- [ ] **Step 2: Run to verify fail** — `../.venv/Scripts/python.exe -m pytest tests/test_catalog_groups.py -v` → FAIL.
- [ ] **Step 3: Implement** — `service.py`: trong vòng lặp đếm hiện có, đồng thời cộng vào dict `(section_id, group)` và dict book-level (giữ nguyên quy tắc suspended/no-Review); khi build node, gom `groups = {g: GroupCounts(...) for ...}`; thêm field `groups` vào 2 schema (default `{}` để tương thích ngược).
- [ ] **Step 4: Run to verify pass** + `tests/test_catalog.py tests/test_catalog_progress.py tests/test_section_items.py` → PASS.
- [ ] **Step 5: Commit** — `git commit -m "feat: catalog per-group progress breakdown (groups on Section/Book)"`

### Task 5: FE types + useQueue `group` + Review page param

**Files:**
- Modify: `web/src/api/types.ts` (SectionNode/BookNode `groups`), `web/src/api/hooks.ts` (QueueParams), `web/src/pages/Review.tsx` (đọc `?group=`)
- Test: `web/src/api/hooks.review.test.tsx`

**Interfaces:**
- Consumes: API shapes Task 3/4.
- Produces: `QueueParams { book?: string; section?: string; group?: string; limit?: number }`; `GroupCounts { total_cards; done_cards; due_count; new_count }`; `SectionNode.groups?: Record<string, GroupCounts>`; Review.tsx truyền `group` vào `useQueue`.

- [ ] **Step 1: Write the failing test** — trong `hooks.review.test.tsx`, mở rộng test "sends book/section/limit": thêm case `useQueue({ group: "sentence" })` → URL có `group=sentence`; và case `useQueue({})` → không có param `group`.
- [ ] **Step 2: Run to verify fail** — `cd web && npm run test -- --run src/api/hooks.review.test.tsx` → FAIL.
- [ ] **Step 3: Implement** — types.ts thêm `GroupCounts` + optional `groups` vào 2 node; hooks.ts thêm `group` vào QueueParams + `if (params.group) qs.set("group", params.group);`; Review.tsx: `const group = params.get("group") ?? undefined;` truyền vào `useQueue({ book, section, group })`.
- [ ] **Step 4: Run to verify pass** — `npm run test -- --run` (cả suite) → PASS.
- [ ] **Step 5: Commit** — `git commit -m "feat(web): queue group param + catalog groups types"`

### Task 6: `SentEnViCard` + CardView case

**Files:**
- Create: `web/src/review/cards/SentEnViCard.tsx`
- Modify: `web/src/review/CardView.tsx` (case `sent_en_vi`)
- Test: `web/src/review/cards/cards.test.tsx`

**Interfaces:**
- Consumes: `TypedCard` shell KHÔNG dùng (card này reveal kiểu TermDefCard, không phải typed) — tự quản state `revealed` như TermDefCard; dùng `ClickableText`, `GradeBar`, `SuspendRow`, `Button`.
- Produces: component `SentEnViCard({ card, onGrade, onSuspend })`, payload fields: `example` (EN, front, ClickableText interactive), `example_vi` (revealed, non-interactive), `term` (collocation, revealed, bold + interactive), `example_source`/`sources` (nhỏ, mờ).

- [ ] **Step 1: Write the failing tests** — trong `cards.test.tsx` thêm fixture `const sentEnVi: QueueCard = { ...base, template: "sent_en_vi", term: "a close relationship", payload: { example: "There is a close relationship between X and Y.", example_vi: "Có mối liên hệ chặt chẽ giữa X và Y.", example_source: "google:cambridge", sources: ["pdf_note"] } }`:
  - front hiện `example`, KHÔNG hiện `example_vi`; nút "Hiện đáp án" tồn tại;
  - click reveal → `answer` chứa `example_vi` + collocation `term` in đậm (data-testid=`collocation`), `example_source` hiện;
  - payload thiếu `example_vi` (`example_vi: ""`) → reveal không crash, dòng nghĩa ẩn;
  - `CardView` template `sent_en_vi` render SentEnViCard (theo pattern test CardView hiện có).
- [ ] **Step 2: Run to verify fail** — `npm run test -- --run src/review/cards/cards.test.tsx` → FAIL.
- [ ] **Step 3: Implement** — copy cấu trúc TermDefCard (state + reveal); layout: front `<ClickableText text={example} />` trong `max-w-prose`; revealed: nghĩa VI (`text-lg`, ClickableText non-interactive) → dòng collocation: `<strong data-testid="collocation"><ClickableText text={card.term} /></strong>`; source/sources như TermDefCard; GradeBar + SuspendRow cuối. CardView thêm `case "sent_en_vi"`.
- [ ] **Step 4: Run to verify pass** — `npm run test -- --run` → PASS.
- [ ] **Step 5: Commit** — `git commit -m "feat(web): SentEnViCard (sentence -> VI meaning + collocation)"`

### Task 7: BookPage — 2 khối phần với progress riêng

**Files:**
- Modify: `web/src/pages/BookPage.tsx`
- Test: `web/src/pages/BookPage.test.tsx`

**Interfaces:**
- Consumes: `SectionNode.groups` (Task 5), `group_of` FE-side KHÔNG cần — BookPage duyệt `Object.entries(section.groups)` theo thứ tự cố định `["collocation", "sentence"]`.
- Produces: hàm render nội bộ; URL review mới: `/review?book=<slug>&section=<id>&group=<g>`.

- [ ] **Step 1: Write the failing tests** — trong `BookPage.test.tsx`:
  - Catalog mock sách có sections với `groups = { collocation: {total_cards: 20, done_cards: 5, ...}, sentence: {total_cards: 20, done_cards: 0, ...} }` → render đúng 2 heading "Học theo collocation" và "Học theo câu", mỗi heading có đúng 1 danh sách Unit; progress từng khối lấy từ groups (done/total đúng); link Unit chứa `&group=collocation` / `&group=sentence` tương ứng.
  - Section có `groups` thiếu `sentence` (hoặc total 0) → khối "Học theo câu" ẩn.
  - Sách 1 nhóm (groups chỉ `sentence`, vd common-phrases) → KHÔNG có heading "Học theo…", render như cũ (Unit list trực tiếp, link không có group).
- [ ] **Step 2: Run to verify fail** — `npm run test -- --run src/pages/BookPage.test.tsx` → FAIL.
- [ ] **Step 3: Implement** — `UnitRow` nhận thêm `group?: string` (progress + href theo groups[group] khi có); BookPage: tính `groupKeys = GROUP_ORDER.filter(g => book.sections.some(s => s.groups?.[g]?.total_cards));` nếu `groupKeys.length >= 2` render 2 section block (heading h2 + ul UnitRow với group); ngược lại render như hiện tại. Heading text: map `collocation → "Học theo collocation"`, `sentence → "Học theo câu"`.
- [ ] **Step 4: Run to verify pass** — `npm run test -- --run` → PASS.
- [ ] **Step 5: Commit** — `git commit -m "feat(web): BookPage two study parts with per-group progress"`

### Task 8: Full verification

- [ ] **Step 1:** `docker start ielts-test-pg` (nếu cần) → `cd api && ../.venv/Scripts/python.exe -m pytest -q` → toàn bộ PASS (baseline 264 + test mới).
- [ ] **Step 2:** `cd web && npm run test -- --run` → PASS (baseline 144 + test mới) và `npm run build` → xanh.
- [ ] **Step 3:** Smoke import thật: `cd api && ../.venv/Scripts/python.exe -c "from app.importers.collocation_merged import CollocationMergedImporter; b = CollocationMergedImporter().parse('../pdf_vocabulary/all_vocabulary_merged.json'); cards = {c.template for s in b.sections for i in s.items for c in i.cards}; assert cards == {'term_def', 'cloze', 'sent_en_vi'}; print('OK', sum(len(s.items) for s in b.sections), 'items')"` → in `OK 1974 items`.
- [ ] **Step 4:** `git status --short` — không file lạ; log commit sạch theo task.

---

## Post-deploy (không thuộc plan code, nhắc owner)

Trên VPS sau deploy: `python -m app.cli import vocab-merged pdf_vocabulary/all_vocabulary_merged.json` (UPSERT, FSRS giữ nguyên). Trước re-import, BookPage vocab-merged chỉ hiện khối collocation (khối sentence ẩn — đã thiết kế).
