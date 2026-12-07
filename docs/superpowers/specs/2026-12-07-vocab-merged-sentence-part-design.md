# Design — Book vocab-merged: 2 phần học (collocation + câu)

Ngày: 2026-12-07 · Trạng thái: chờ duyệt

## Intent & why

Sách `vocab-merged` (Vocabulary for IELTS) hiện chỉ có phần học theo collocation
(mỗi item 2 thẻ: `term_def` + `cloze`). Nguồn `all_vocabulary_merged.json` vừa bổ
sung `example_vi` cho cả 1974 item (25 units — đã verify đủ 100%). Ta muốn cùng
sách đó có **thêm phần học theo câu**: 1 thẻ câu hỏi = câu tiếng Anh, đáp án =
nghĩa tiếng Việt + collocation tương ứng. Từ tiếng Anh trên thẻ phải click được
để tra dictionary (feature `ClickableText` đã có).

## Goals / Non-goals

**Goals**
- Sách `vocab-merged` hiển thị 2 phần: "Học theo collocation" (như cũ) và "Học
  theo câu" (mới), mỗi phần có progress riêng trên BookPage.
- Thẻ câu mới: câu hỏi = `example` (EN, clickable từng từ), đáp án = `example_vi`
  + collocation (`term`) in đậm — nút "Hiện đáp án", **không gõ**, **1 chiều
  EN→VI** (không chiều ngược).
- Re-import UPSERT không mất lịch sử FSRS của thẻ cũ; thẻ mới được thêm tự động.

**Non-goals / Anti-goals**
- Không đổi schema DB (không migration).
- Không chiều VI→EN, không gõ đáp án cho thẻ câu.
- Không tách sách ảo thứ 2 (mất ý nghĩa "1 sách, 2 phần").
- Không đổi hành vi sách khác (common-phrases giữ nguyên 2 thẻ en_vi/vi_en).

## Approaches đã cân nhắc

1. **[CHỌN] 1 item → 3 thẻ + filter theo nhóm thẻ (template-group).** Thêm thẻ
   `sent_en_vi` vào importer vocab-merged; queue filter + catalog breakdown phân
   nhóm thẻ qua 1 bảng ánh xạ template→group ở backend. Ưu: không đổi schema, id
   ổn định, CardsetPicker tự thấy thẻ mới, ít code. Nhược: ánh xạ template→group
   là 1 constant phải cập nhật khi thêm loại thẻ sau này (chấp nhận được — v1).
   Mapping chỉ phục vụ queue filter; UI phân nhóm do BookPage quyết định theo
   số nhóm có thẻ (call của builder sau builder-check, owner không phản đối).
2. Sách ảo thứ 2 (`vocab-merged-sentences`, track=sentence): đơn giản nhất nhưng
   BookPage hiện 2 sách — sai yêu cầu. Loại.
3. Section 2 cấp (parent/child) + thêm cột `Card.card_group` (migration): giải
   quyết tổng quát hơn nhưng overkill cho nhu cầu hiện tại. Loại (có thể quay
   lại nếu sau này cần nhiều cấp/nhiều nhóm thẻ).

## Design

### Backend (API)

**Ánh xạ nhóm thẻ** — 1 constant mới (vd `app/catalog/groups.py`):
```python
CARD_GROUPS = {
    "collocation": ("term_def", "cloze"),
    "sentence": ("sent_en_vi", "en_vi", "vi_en"),
}
```

**Importer `collocation_merged.py`**: thêm vào payload `"example_vi"` và thêm thẻ
thứ 3 `ParsedCard("sent_en_vi", 2)`. (Sách khác không đụng.)

**`GET /api/review/queue`**: thêm query param `group: str | None` (validate thuộc
keys của `CARD_GROUPS`, sai → 422). Khi có, filter `Card.template.in_(...)`.

**Hành vi khi KHÔNG truyền `group`** (đã chốt với owner): trả cả 3 template —
chấp nhận thẻ câu mới trộn vào queue mặc định ngay sau re-import. Luồng chính
trên BookPage luôn truyền `group` nên không bị trộn; queue không-group còn gặp
qua CardsetPicker (user tự chọn thẻ). Không backfill Review. Hệ quả đã chấp
nhận: daily-new pacing trên queue mặc định tăng vọt buổi đầu sau deploy.

**Goal**: KHÔNG tách theo nhóm (non-goal, chốt với owner) — goal đếm thẻ được
chấm bất kể nhóm, không đụng code goals.

**`/review/counts` + Home**: giữ nguyên (non-goal, chốt với owner) — số due/new
toàn cục sẽ tăng thêm ~1974 thẻ new sau re-import, chấp nhận.

**Catalog progress riêng từng phần**: `build_catalog` tính thêm breakdown theo
nhóm; `SectionNode` và `BookNode` có thêm:
```jsonc
"groups": { "collocation": {total, done, due, new}, "sentence": {total, done, due, new} }
```
Logic đếm giữ nguyên quy tắc hiện có (suspended excluded; no-Review = new).
Sách không có thẻ của nhóm nào → nhóm đó vắng/0.

### Frontend (web)

**Card mới `SentEnViCard`** (`web/src/review/cards/SentEnViCard.tsx`) — kiểu
reveal như TermDefCard:
- Front: `example` EN qua `ClickableText` (click từ → dictionary popover) +
  nút "Hiện đáp án".
- Revealed: `example_vi` (ClickableText non-interactive) + dòng collocation
  `term` in đậm (ClickableText interactive) + `example_source`/sources nhỏ mờ.
- `CardView` thêm case `sent_en_vi`.

**BookPage**: render theo số nhóm có thẻ (`total > 0`) trong `groups` của sách.
- Sách ≥2 nhóm (thực tế = vocab-merged): 2 khối phần theo thứ tự "Học theo
  collocation" → "Học theo câu"; mỗi khối là danh sách Unit giống `UnitRow`
  hiện tại nhưng progress lấy từ `groups[<nhóm>]` và link review kèm
  `&group=<nhóm>`. Nhóm nào `total = 0` (vd chưa re-import) → **ẩn khối đó**.
- Sách 1 nhóm (common-phrases): render như hiện tại (không đổi).
- Header card sách: giữ progress tổng.

**Review.tsx / useQueue**: đọc param `group` từ URL, truyền xuống `/review/queue`.

**CardsetPicker**: không đổi — thẻ mới hiện tự nhiên theo template.

### Dữ liệu & vận hành

- Importer đổi → **phải re-import trên server khi deploy**
  (`python -m app.cli import vocab-merged pdf_vocabulary/all_vocabulary_merged.json`);
  UPSERT theo natural key, FSRS cũ giữ nguyên, thẻ `sent_en_vi` mới là thẻ new.
- JSON `.bak` không commit; CLAUDE.md (unit 12→25 + note skill) commit kèm buổi này.

## Acceptance criteria

1. API: `GET /review/queue?book=vocab-merged&group=sentence` chỉ trả thẻ
   `sent_en_vi`; không truyền `group` trả cả 3 template (test).
2. API: catalog trả `groups` breakdown đúng quy tắc suspended/new (test).
3. Importer: parse vocab-merged sinh 3 thẻ/item, payload có `example_vi` (test);
   re-import idempotent, không mất Review cũ (test idempotent hiện có mở rộng).
4. FE: BookPage vocab-merged hiển thị 2 khối phần với progress riêng (test);
   sách 1 nhóm không đổi (test).
5. FE: thẻ câu — click từ EN mở popover dictionary; reveal hiện nghĩa VI +
   collocation đậm (test); chấm điểm/suspend/undo hoạt động qua shell hiện có.
6. `pytest` (từ `api/`) + `npm run test -- --run` + `npm run build` xanh.

## Còn dành cho người thực thi (builder's latitude)

- Tên file/đặt chỗ constant `CARD_GROUPS`, chi tiết split highlight câu EN.
- Presentation chi tiết của SentEnViCard theo skill ui-ux-pro-max (bắt buộc nạp
  khi làm FE theo CLAUDE.md).
