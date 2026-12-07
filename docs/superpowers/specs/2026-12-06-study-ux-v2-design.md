# Feature Batch: Study UX v2 — Design (2026-12-06)

## Intent & Why
Sau khi dùng bản UI overhaul, user (người học thật) báo 7 vấn đề: thiếu ví dụ trên thẻ
collocation, tra từ sai phạm (bôi cả tiếng Việt), pace chặn việc học hăng, không có
"Biết rồi"/quản lý thẻ đã biết, trang chủ không có book cover + progress theo unit,
thiếu nút thoát khi đang học, và title mobile bị crop.

## Goals (map 1:1 với yêu cầu)
- **#0** TermDefCard hiện câu ví dụ (payload đã có `example`, chỉ chưa render).
- **#1** Tra từ CHỈ áp cho text tiếng Anh (term, example). `definition_vi` và câu tiếng Việt
  hiển thị plain, không bôi vàng clickable.
- **#2** Pace đổi semantics: target hàng ngày (không chặn). Hết target vẫn học tiếp tự do.
  Home hiện progress hàng ngày (đã ôn hôm nay / target); đạt target lần đầu trong ngày →
  bonus điểm (PointEvent `daily_goal`) + streak ngày tăng.
- **#3** Nút "Biết rồi" dưới GradeBar (hàng riêng, chỉ hiện sau khi chấm) → thẻ bị suspend
  (không bao giờ due lại). Trang /suspended liệt kê + nút khôi phục.
- **#4** Home: theo track (collocation/sentence) → book card với cover ảnh + progress;
  bấm book → trang book với danh sách Unit + progress từng unit (x/total, unit hoàn thành
  khi mọi card KHÔNG bị suspend đều có Review). Covers: `collocation.jpg` (bìa Cambridge
  Vocabulary for IELTS), `sentence.jpg` (ảnh nhà) trong `web/public/covers/`.
- **#5** Nút "Thoát" trên trang Review → về Home (không mất gì: queue là stateless).
- **#6** Header Home responsive: không crop title trên mobile (nav xuống dòng riêng hoặc
  thu gọn).

## Non-goals
- Không đổi thuật toán FSRS, không đổi natural-key/importer, không đổi deploy flow.
- Không làm spaced "suspend với ngày quay lại" — Biết rồi là vĩnh viễn cho đến khi
  khôi phục thủ công.
- Không đổi logic goal tuần (weekly goal giữ nguyên; daily là lớp hiển thị + bonus riêng).

## Constraints
- TDD theo CLAUDE.md; test trước khi code logic; sau code chạy lại toàn bộ suite.
- Migration Alembic mới PHẢI idempotent, không phá dữ liệu (chỉ thêm column/table).
- Không thêm dependency mới.
- UI dùng skill ui-ux-pro-max (token teal/orange + primitives đã có từ UI overhaul).

## Approaches đã cân nhắc
1. **Suspend = cột `Review.suspended` + daily = suy ra từ `PointEvent` (CHỌN)** — ít thay
   đổi schema nhất (1 column + 0 bảng mới), daily streak/điểm suy ra từ PointEvent
   `daily_goal` đã ghi khi đạt target (không cần bảng DailyLog).
2. Bảng DailyLog riêng + bảng SuspendedCard riêng — rejected: thêm 2 bảng cho state
   suy ra được, nặng migration.
3. Suspend bằng FSRS State custom — rejected: py-fsrs State enum không có suspended,
   lạm dụng state number gây rối scheduling.

## Thiết kế chi tiết

### Backend — model + migration (0004_daily_suspended)
- `Review.suspended: Mapped[bool]` default False, index (`ix_review_user_suspended`).
- Không bảng mới. Daily: `reviews_today` = count(ReviewLog.user_id, reviewed_at >= day_start);
  `daily_target` = pace mapping (chill=5, standard=10, hardcore=20, từ `User.pace`).
  Bonus đã phát hôm nay = tồn tại PointEvent `type='daily_goal'` ngày hôm nay →
  phát đúng 1 lần/ngày khi `reviews_today >= daily_target` (tại lúc chấm thẻ, trong
  cùng transaction với grade).

### Backend — review flow
- `build_queue`: bỏ cap theo `remaining_new_today` (pace không còn chặn); new cards
  fill room sau due, cap server `DEFAULT_DUE_CAP=200` giữ nguyên; **exclude**
  `Review.suspended == True` ở cả due lẫn new.
- `POST /review/suspend {card_id}`: tạo Review nếu chưa có (FSRS state như "new đã
  chấm Good" để thống nhất), set `suspended=True`; trả 404 nếu card không tồn tại.
- `POST /review/unsuspend {card_id}`: set `suspended=False`.
- `GET /review/suspended`: list card đã suspend (term, template, book, section) + phân trang.
- `CountsOut` thêm `reviews_today`, `daily_target`, `daily_met`, `streak_days`
  (streak = số ngày liên tục có PointEvent `daily_goal`, tính lùi từ hôm nay/hôm qua).
- Grade path: sau khi ghi Review/Log, nếu `reviews_today >= daily_target` và chưa có
  PointEvent `daily_goal` hôm nay → thêm PointEvent (points = `POINTS_DAILY_BONUS`,
  thêm setting này, mặc định 10) + cập nhật `user.points_total`.

### Backend — catalog progress
- `CatalogOut`: mỗi Section thêm `total_cards`, `done_cards` (card có Review, không
  suspend); Book thêm `total_cards`, `done_cards` (gộp sections). Unit hoàn thành =
  `done_cards == total_cards`.
- Query đếm theo group, 1 round-trip (subquery count review per section) — giữ p95 <50ms.

### Frontend
- **Home**: header responsive (`flex-wrap`/stack mobile) fix #6; thêm card "Tiến độ
  hôm nay" (progress bar reviews_today/daily_target, label "Đã vượt mục tiêu ✓" khi
  met, streak 🔥 thay bằng SVG flame + số ngày — không emoji); thay BrowseTree bằng
  2 book card (cover ảnh + tên + progress %); bấm → `/book/:slug`.
- **/book/:slug mới**: cover nhỏ + tên book; danh sách Unit với progress `x/y` +
  badge "Hoàn thành" (tone teal) khi done; bấm unit → `/review?book=...&section=...`.
- **Review**: nút "Thoát" (ghost, góc phải header) → `/`; sau khi chấm, dưới GradeBar
  hàng riêng: nút "Biết rồi" (variant danger-outline/dimmed + text mô tả "không ôn lại
  nữa") → gọi suspend rồi advance index; loading skeleton giữ sr-only text.
- **/suspended mới**: danh sách thẻ đã Biết rồi (term + book/unit), nút "Học lại"
  (unsuspend). Link từ Profile (hoặc Home footer) — để tránh lộ linh tinh, đặt link ở
  Profile section "Thẻ đã biết".
- **ClickableText**: thêm prop `interactive?: boolean` (default true); các chỗ render
  tiếng Việt (`definition_vi`, front `vi_en`) truyền false → plain text không bôi vàng.
- **TermDefCard**: answer side thêm câu ví dụ (in đậm term trong câu nếu match, dùng
  logic cloze có sẵn) + example_source muted. Kiểm tra test trước khi đổi DOM.
- **WordPopover/GradeBar/TypedCard**: không đổi logic.

### Data/comments
- Covers copy từ ảnh user đính kèm vào `web/public/covers/` (collocation.jpg,
  sentence.jpg), tối ưu kích thước nếu nặng.

## Verification
- pytest: suite hiện tại xanh + test mới (queue exclude suspended; suspend/unsuspend
  API; daily bonus phát đúng 1 lần; counts mới; catalog progress).
- vitest: 105 test hiện tại + test mới (Home book cards; unit progress; Biết rồi row;
  ClickableText non-interactive; book page).
- npm run build + docker build (nếu cần).
