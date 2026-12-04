# Prompt khởi động build — IELTS Phrase Trainer

> Dán nguyên phần dưới đây vào Claude Code để bắt đầu.

---

Xây web app học tiếng Anh theo sách, giãn cách kiểu Anki. **Tuân thủ `CLAUDE.md`** (tech stack, mô hình dữ liệu, ID ổn định, multi-agent). **Đi theo quy trình superpowers**: bắt đầu bằng `brainstorming` để chốt kiến trúc + luồng màn hình, rồi `writing-plans`, rồi mới code theo TDD. Đừng nhảy vào code trước khi chốt plan với tôi.

## Mục tiêu
Hai mục học, mỗi mục chứa nhiều sách; **mỗi sách schema khác nhau** nên phải dùng importer adapter riêng, KHÔNG hardcode theo sách đầu tiên:

### A. Học theo cụm / collocation — sách đầu: `pdf_vocabulary/all_vocabulary_merged.json`
- Nhóm theo **unit** (dict `"1".."12"`, mỗi unit có `items[]`).
- Mỗi item sinh **2 thẻ**:
  1. `term` → `definition_vi` + info (kind, nguồn).
  2. `example` có **cloze/in đậm `term`** → `definition_vi`.

### B. Học theo câu — sách đầu: `pdf_vocabulary/1000_common_phrases.json`
- File **phẳng** (list `{english, vietnamese}`, 857 câu, không unit) → tự chia bài ~20 câu (`Part 1..N`).
- Mỗi item sinh **2 thẻ**: EN→VI và VI→EN (gõ đáp án, chấm chấp nhận sai số nhẹ: hoa/thường, dấu câu, khoảng trắng).

## Yêu cầu linh hoạt (quan trọng)
Cách nhóm phải cấu hình **theo từng sách**: sách này theo unit, sách sau có thể theo lesson, hoặc phẳng (before/after). Dùng lớp `Section` chung + `grouping_label` như trong `CLAUDE.md`. Thêm sách mới = viết importer mới, **không sửa schema DB**.

## Tra từ điển
Click vào **bất kỳ từ** trong term/example/definition → tra `oxford_dictionary.json` (`entries[<headword>]`, lowercase, thử lemma). Có → popover: nghĩa + IPA + nút phát âm (`audio_uk/us`). Không có → mở link `https://www.oxfordlearnersdictionaries.com/definition/english/{word}`.

## Ôn tập (FSRS)
- Lập lịch **theo từng Card × User** (py-fsrs). Thang Again/Hard/Good/Easy, phím tắt 1–4.
- Giới hạn thẻ mới/ngày, đếm due, "đến hạn hôm nay", lưu & tiếp tục phiên.
- Học theo Section hoặc trộn due nhiều Section.
- Tối ưu tham số FSRS theo log mỗi user (cron hằng tuần).

## Đa người dùng
≥50 user, đăng nhập (session cookie + Argon2). Mọi tiến độ tách riêng theo user.

## Import — ID ổn định
`Item.id`/`Card.id` tất định từ natural key `(book_slug, section.order, term/index, template)`. Re-import là **UPSERT**, giữ nguyên lịch sử `Review`. Pipeline: validate schema → chuẩn hoá → khử trùng lặp → cờ "cần review tay" → nạp Postgres. Idempotent.

## Non-goals
Không audio sách gốc; không sinh nội dung bằng AI lúc chạy; không Redis/Celery/K8s.

## Acceptance criteria (mỗi phần phải verify thật)
- Import `all_vocabulary_merged.json` → 12 Section, 1974 Item, mỗi item 2 Card; re-import lần 2 không đổi id, không mất Review.
- Import `1000_common_phrases.json` → tự chia Part, 857 Item, mỗi item 2 Card EN↔VI.
- Flow ôn: due đúng, chấm 1–4 cập nhật lịch, chấm gõ đáp án đúng tolerance.
- Click từ: có trong từ điển → popover; không có → link Oxford đúng URL.
- `docker compose up` chạy toàn bộ; Alembic migrate tự động.
- p95 API < 50ms ở thao tác chấm thẻ.

## Multi-agent (tránh tràn context)
- Không đọc trọn file dữ liệu lớn vào context chính; khảo sát bằng script in mẫu/thống kê, hoặc subagent Explore trả tóm tắt.
- Giao mỗi việc độc lập (importer 1 sách, 1 màn hình, bộ test) cho subagent với brief + acceptance criteria; nhận lại tóm tắt/diff.
- Dùng `dispatching-parallel-agents` cho việc song song, `subagent-driven-development` khi thực thi plan.

**Bắt đầu bằng `brainstorming` — hỏi tôi những điểm chưa rõ về luồng màn hình trước khi viết plan.**
