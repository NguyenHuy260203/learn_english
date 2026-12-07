# Study UX v3 — Fixes & Undo Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Sửa 2 lỗi UI (title "Part 1 — Part 1", link "Thẻ đã biết" trùng), thêm nút reset tiến độ học ở Profile (confirm bằng typing "Confirm"), và thêm undo thẻ vừa chấm trong phiên ôn.

**Architecture:** (1) Sửa importer `common-phrases` (title rỗng) + re-import UPSERT theo natural key — không mất lịch sử FSRS. (2) Xoá 1 trong 2 link trùng ở Home. (3) Endpoint `POST /api/me/reset-progress` xoá Review/ReviewLog/PointEvent/UserStreak của user, frontend Profile thêm danger-zone có confirm typing. (4) Undo thuần frontend: cho quay lại thẻ trước trong queue, chấm lại sẽ POST grade lần nữa (double-grade — tradeoff đã ghi rõ ở Task 4).

**Tech Stack:** FastAPI + SQLAlchemy 2.0 (async) + Alembic-free (không đổi schema); React 18 + TS + Tailwind + TanStack Query + MSW/vitest; pytest-asyncio + httpx ASGI.

**Spec:** Yêu cầu trực tiếp của user 07/12/2026 (4 mục, kèm 2 ảnh chụp màn hình). Thiết kế tham chiếu `docs/superpowers/specs/2026-12-06-study-ux-v2-design.md` cho pattern suspend/unsuspend.

## Global Constraints

- Item.id/Card.id ổn định theo natural key; re-import là UPSERT, TUYỆT ĐỐI không delete card (mất lịch sử FSRS).
- Không đổi schema DB → không cần migration Alembic trong plan này.
- Không commit secret; commit/push chỉ khi user yêu cầu (AGENTS.md).
- Frontend phải qua review skill `ui-ux-pro-max` trước khi duyệt (user pref).
- Test thật phải chạy xanh trước khi báo xong: `pytest` (api, cần Postgres test DB) và `npm run test` + `npm run build` (web).
- Bản dịch UI tiếng Việt, giữ thuật ngữ kỹ thuật tiếng Anh (user pref).
- idempotency: reset-progress gọi 2 lần lần 2 phải trả 0 rows, không lỗi.

## Review Focus

- Re-import common-phrases không được tạo section/item/card mới (natural key giữ nguyên) — test: chạy `load()` 2 lần, đếm rows không đổi (Task 1, pin bằng `test_import_idempotent.py` style trong test importer).
- Reset progress với user chưa có dữ liệu gì → 200, đếm = 0, không 500 (Task 2, test riêng).
- Reset progress phải xoá cả suspended flag (nằm trong Review row) → trang /suspended trống sau reset (Task 2, assert trong test API).
- Undo sau khi đã undo 1 lần rồi chấm lại → không double-advance (index chỉ +1 mỗi lần chấm) (Task 3, test).
- Undo KHÔNG hiện khi thẻ trước bị suspend ("Biết rồi") — chỉ cho undo rating (Task 3, test).
- Confirm typing phân biệt hoa/thường: "confirm" (thường) KHÔNG mở nút (Task 2, test FE).
- Sách khác (vocab-merged, label "Unit 1" + title "Education") KHÔNG bị ảnh hưởng bởi đổi importer (Task 1, test importer không đụng file khác + test FE join đã filter sẵn).

---

### Task 1: Fix title "Part N — Part N" (importer + re-import)

**Files:**
- Modify: `api/app/importers/common_phrases.py:42`
- Test: `api/tests/test_importer_phrases.py`

**Interfaces:**
- Consumes: `ParsedSection(order, label, title, items)` từ `app/importers/base.py`.
- Produces: Section title = `""` cho common-phrases; `BookPage.tsx` KHÔNG đổi (join đã filter falsy → render "Part 1").

- [ ] **Step 1: Sửa test hiện có thành failing test**

Trong `api/tests/test_importer_phrases.py`, thêm assert vào test parse sections:

```python
def test_section_title_not_duplicate_label():
    imp = CommonPhrasesImporter()
    parsed = imp.parse(str(PHRASES_PATH))  # path như test hiện tại dùng
    sec = parsed.sections[0]
    assert sec.label == "Part 1"
    assert sec.title == ""  # BookPage join label — title; title rỗng tránh "Part 1 — Part 1"
```

- [ ] **Step 2: Chạy test verify FAIL**

Run: `cd api && python -m pytest tests/test_importer_phrases.py -v`
Expected: FAIL — title hiện tại là "Part 1".

- [ ] **Step 3: Sửa importer**

`common_phrases.py:42`: đổi `title=f"Part {part}"` → `title=""`.

- [ ] **Step 4: Chạy test verify PASS + idempotency**

Run: `cd api && python -m pytest tests/test_importer_phrases.py tests/test_import_idempotent.py -v`
Expected: PASS hết. Nếu `test_import_idempotent.py` assert title cụ thể, cập nhật expectation sang `""`.

- [ ] **Step 5: Commit**

```bash
git add api/app/importers/common_phrases.py api/tests/test_importer_phrases.py
git commit -m "fix: common-phrases section title duplicates label (Part 1 — Part 1)"
```

- [ ] **Step 6: Re-import book (deploy-time, sau khi merge)**

Lệnh chạy trong container api trên server prod (UPSERT, không mất tiến độ):
`docker compose -f docker-compose.prod.yml exec api python -m app.cli import common-phrases pdf_vocabulary/1000_common_phrases.json`
(Tham chiếu DEPLOY.md nếu path/volume khác.) Verify: GET /api/catalog → sections common-phrases có `title: ""`.

---

### Task 2: Reset tiến độ học ở Profile (API + FE confirm typing)

**Files:**
- Create: `api/app/review/reset.py` (service)
- Modify: `api/app/api/users.py` (endpoint)
- Test: `api/tests/test_me.py` (thêm class/hàm reset)
- Modify: `web/src/api/hooks.ts` (useResetProgress)
- Modify: `web/src/pages/Profile.tsx` (danger zone)
- Test: `web/src/pages/Profile.test.tsx`

**Interfaces:**
- Produces API: `POST /api/me/reset-progress` body `{confirm: string}`; confirm !== "Confirm" → 400; success → `{ok: true, reviews_deleted: int, logs_deleted: int, points_removed: int}`. Auth required (get_current_user).
- Produces service: `reset_user_progress(db: AsyncSession, user: User) -> dict` trong `app/review/reset.py` — xoá ReviewLog, Review (gồm suspended), PointEvent theo user_id; xoá row UserStreak; `user.points_total = 0`; commit. KHÔNG đụng WeeklyGoal (quyết định: goal tuần là dữ liệu riêng, giữ nguyên).
- Produces hook: `useResetProgress()` — mutation POST; onSuccess: `qc.clear()`.

- [ ] **Step 1: Viết failing test API**

Thêm vào `api/tests/test_me.py` (dùng fixture `client`, `db_session`, pattern register như `test_review_flow.py`):

```python
@pytest.mark.asyncio
async def test_reset_progress_requires_exact_confirm(client, db_session):
    await _register(client)
    r = await client.post("/api/me/reset-progress", json={"confirm": "confirm"})
    assert r.status_code == 400

@pytest.mark.asyncio
async def test_reset_progress_clears_all_review_data(client, db_session):
    slug, [card] = await _seed_review_data(client, db_session)  # seed 1 card + grade + suspend helper
    r = await client.post("/api/me/reset-progress", json={"confirm": "Confirm"})
    assert r.status_code == 200
    body = r.json(); assert body["ok"] is True and body["reviews_deleted"] >= 1
    counts = (await client.get("/api/review/counts")).json()
    assert counts["reviews_today"] == 0 and counts["due_now"] == 0
    suspended = (await client.get("/api/review/suspended")).json()
    assert suspended["total"] == 0
    state = (await client.get("/api/goals/current")).json()
    assert state["points_total"] == 0
    # idempotent lần 2
    r2 = await client.post("/api/me/reset-progress", json={"confirm": "Confirm"})
    assert r2.status_code == 200 and r2.json()["reviews_deleted"] == 0
```

Helper seed: register → grade 1 card (POST /api/review/grade rating 3) → suspend 1 card (POST /api/review/suspend) → suspend thêm card nữa để test suspended list rỗng.

- [ ] **Step 2: Chạy verify FAIL**

Run: `cd api && python -m pytest tests/test_me.py -v`
Expected: FAIL 404 (chưa có endpoint).

- [ ] **Step 3: Implement service + endpoint**

`api/app/review/reset.py`:

```python
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.gamification import PointEvent, UserStreak
from app.models.review import Review, ReviewLog
from app.models.user import User

async def reset_user_progress(db: AsyncSession, user: User) -> dict:
    """Xoá toàn bộ lịch sử học của user. KHÔNG đụng WeeklyGoal."""
    logs = await db.execute(delete(ReviewLog).where(ReviewLog.user_id == user.id))
    reviews = await db.execute(delete(Review).where(Review.user_id == user.id))
    points = await db.execute(delete(PointEvent).where(PointEvent.user_id == user.id))
    await db.execute(delete(UserStreak).where(UserStreak.user_id == user.id))
    user.points_total = 0
    await db.commit()
    return {"ok": True,
            "reviews_deleted": reviews.rowcount,
            "logs_deleted": logs.rowcount,
            "points_removed": points.rowcount}
```

`api/app/api/users.py` — thêm:

```python
class ResetProgressIn(BaseModel):
    confirm: str

@router.post("/me/reset-progress")
async def reset_progress(body: ResetProgressIn, user=Depends(get_current_user), db=Depends(get_db)):
    if body.confirm != "Confirm":
        raise HTTPException(400, "Xác nhận chưa đúng — gõ chính xác từ Confirm")
    return await reset_user_progress(db, user)
```

- [ ] **Step 4: Chạy verify PASS**

Run: `cd api && python -m pytest tests/test_me.py -v`
Expected: PASS.

- [ ] **Step 5: Viết failing test FE**

Thêm vào `web/src/pages/Profile.test.tsx` (MSW handler POST `/api/me/reset-progress` → 200; theo pattern test hiện có):

```tsx
it("reset progress: confirm typing gates the action", async () => {
  renderProfile();
  await userEvent.click(await screen.findByRole("button", { name: "Đặt lại tiến độ học" }));
  expect(screen.getByTestId("reset-confirm-panel")).toBeInTheDocument();
  const btn = screen.getByRole("button", { name: "Xoá toàn bộ lịch sử học" });
  expect(btn).toBeDisabled();                       // input rỗng
  await userEvent.type(screen.getByLabelText(/Gõ Confirm để xác nhận/), "confirm");
  expect(btn).toBeDisabled();                       // sai hoa/thường
  await userEvent.clear(screen.getByLabelText(/Gõ Confirm để xác nhận/));
  await userEvent.type(screen.getByLabelText(/Gõ Confirm để xác nhận/), "Confirm");
  expect(btn).toBeEnabled();
  await userEvent.click(btn);
  expect(await screen.findByText(/Đã đặt lại/)).toBeInTheDocument();
});
```

- [ ] **Step 6: Chạy verify FAIL**

Run: `cd web && npm run test -- Profile`
Expected: FAIL — chưa có panel/nút.

- [ ] **Step 7: Implement FE**

`hooks.ts`:

```ts
export function useResetProgress() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => apiFetch<{ ok: boolean }>("/api/me/reset-progress", { method: "POST", body: { confirm: "Confirm" } }),
    onSuccess: () => qc.clear(),
  });
}
```

`Profile.tsx` — section mới sau "Thống kê", trong Card viền đỏ nhạt (`border-red-200`), tiêu đề "Vùng nguy hiểm", mô tả "Xoá toàn bộ lịch sử học (mọi thẻ, mọi sách): điểm, chuỗi, thẻ đã biết. Không thể hoàn tác.":

- Nút `variant="danger"`, text "Đặt lại tiến độ học" → toggle panel `data-testid="reset-confirm-panel"`.
- Panel: `Input` với `aria-label="Gõ Confirm để xác nhận"` ( Controlled state `confirmText`), dòng cảnh báo, Button `variant="danger"` text "Xoá toàn bộ lịch sử học" `disabled={confirmText !== "Confirm" || reset.isPending}`.
- onSuccess: hiện "Đã đặt lại tiến độ học." + `qc.clear()` (hook lo) rồi `navigate("/")` sau 1.5s (setTimeout, cleanup khi unmount) — về trang chủ, caches đã clear nên Home refetch counts = 0.
- onError: `role="alert"` "Không reset được, vui lòng thử lại."

- [ ] **Step 8: Chạy verify PASS + build**

Run: `cd web && npm run test -- Profile && npm run build`
Expected: PASS + build xanh.

- [ ] **Step 9: Commit**

```bash
git add api/app/review/reset.py api/app/api/users.py api/tests/test_me.py web/src/api/hooks.ts web/src/pages/Profile.tsx web/src/pages/Profile.test.tsx
git commit -m "feat: reset study progress from profile with typed confirmation"
```

---

### Task 3: Undo thẻ vừa chấm trong phiên ôn (FE-only, double-grade)

**Files:**
- Modify: `web/src/pages/Review.tsx`
- Test: `web/src/pages/Review.test.tsx`

**Interfaces:**
- Consumes: `cards: QueueCard[]`, `index` hiện có; `useGrade`.
- Produces: state `lastAction: "grade" | "suspend" | null`; nút `data-testid="undo-card"` text "⮌ Quay lại thẻ trước" trong header row, chỉ hiện khi `index > 0 && lastAction === "grade"`.

**Thiết kế (tradeoff ghi rõ):** Undo chỉ đưa người dùng quay lại thẻ trước; khi chọn lại option, FE POST `/api/review/grade` LẦN NỮA cho card đó. FSRS nhận 2 grade liên tiếp (cách nhau vài giây) → lịch cuối cùng theo rating mới nhất = đúng mục tiêu "cập nhật thời gian học cho thẻ cũ". Chấp nhận v1: reps +1 và 2 dòng ReviewLog; KHÔNG cần endpoint undo server-side (tránh phức tạp revert điểm/goal khi grade đầu tiên award new-card). Comment tradeoff ngay trên code.

- [ ] **Step 1: Viết failing test**

Thêm vào `web/src/pages/Review.test.tsx` (theo MSW handler queue/grade hiện có):

```tsx
it("undo returns to the previous card and re-grades it", async () => {
  // queue 2 cards từ handler hiện có; chấm card 1 = Good → card 2 hiện + nút undo
  // click undo → front text card 1 hiện lại → chấm Easy
  // assert: grade endpoint nhận rating 4 cho card_id của card 1 (đọc request body trong handler)
});
it("undo is hidden when the previous card was suspended", async () => {
  // suspend card 1 ("Biết rồi") → card 2 → KHÔNG có nút undo-card
});
```

- [ ] **Step 2: Chạy verify FAIL**

Run: `cd web && npm run test -- Review`
Expected: FAIL — không tìm thấy `undo-card`.

- [ ] **Step 3: Implement**

`Review.tsx`:
- Thêm `const [lastAction, setLastAction] = useState<"grade" | "suspend" | null>(null);`
- `onGrade`: thêm `setLastAction("grade");` trước `setIndex`.
- `onSuspend`: thêm `setLastAction("suspend");` (giữ flow suspend hiện tại).
- Header row: trước nút Thoát:

```tsx
{index > 0 && lastAction === "grade" && (
  <Button variant="ghost" size="sm" data-testid="undo-card" aria-label="Quay lại thẻ trước để chấm lại"
    onClick={() => { setLastAction(null); setIndex((i) => i - 1); }}>
    Quay lại thẻ trước
  </Button>
)}
```

- Comment tradeoff double-grade ngay trên `onGrade`. Undo KHÔNG đụng `[cards]`-reset effect (chạy theo cards mới thôi).

- [ ] **Step 4: Chạy verify PASS + build**

Run: `cd web && npm run test -- Review && npm run build`
Expected: PASS + build xanh.

- [ ] **Step 5: Commit**

```bash
git add web/src/pages/Review.tsx web/src/pages/Review.test.tsx
git commit -m "feat: undo last graded card in review session"
```

---

### Task 4: Xoá link "Thẻ đã biết" trùng ở Home

**Files:**
- Modify: `web/src/pages/Home.tsx:66-73` (xoá block `<p>` chứa Link /suspended)
- Test: `web/src/pages/Home.test.tsx`

**Interfaces:** Không đổi — `BookCards.tsx:118-125` đã render link; giữ nguyên nó.

- [ ] **Step 1: Thêm failing test**

Trong `Home.test.tsx` thêm:

```tsx
it("renders exactly one 'Thẻ đã biết' link", async () => {
  renderHome();
  const links = await screen.findAllByRole("link", { name: /Thẻ đã biết/ });
  expect(links).toHaveLength(1);
});
```

- [ ] **Step 2: Chạy verify FAIL**

Run: `cd web && npm run test -- Home`
Expected: FAIL — length 2.

- [ ] **Step 3: Xoá block trùng trong Home.tsx**

Xoá dòng 66-73 (toàn bộ `<p><Link to="/suspended">…</Link></p>` sau `<BookCards />`).

- [ ] **Step 4: Chạy verify PASS + build**

Run: `cd web && npm run test -- Home && npm run build`
Expected: PASS + build xanh.

- [ ] **Step 5: Commit**

```bash
git add web/src/pages/Home.tsx web/src/pages/Home.test.tsx
git commit -m "fix: duplicate 'Thẻ đã biết' link on home page"
```

---

### Task 5: Kiểm thử tích hợp cuối (whole-branch)

- [ ] **Step 1: Chạy toàn bộ test**

Run: `cd api && python -m pytest -v` và `cd web && npm run test && npm run build`
Expected: toàn bộ xanh (API cần Postgres test DB — xem ops/ hoặc docker compose dev).

- [ ] **Step 2: (User thực hiện lúc deploy)** Re-import common-phrases theo Task 1 Step 6 để title hiện tại trong DB được UPSERT thành `""`.

- [ ] **Step 3: Verification-before-completion** — skill bắt buộc trước khi báo xong: đối chiếu từng acceptance (title không trùng, 1 link, reset flow, undo flow) với output test thật.
