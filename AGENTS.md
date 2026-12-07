# IELTS Phrase Trainer — Project Guide

Web app học tiếng Anh theo sách, giãn cách kiểu Anki (FSRS). Chạy trọn trong Docker, phục vụ ≥50 người dùng. Trọng tâm: luyện **chủ động** để dùng ngay trong bài thi + giao tiếp. Không dùng audio sách gốc (audio phát âm *từ* của Oxford thì được).

Hai mục học:
- **Học theo cụm/collocation** — mỗi item 2 thẻ: (1) từ/cụm → nghĩa+info, (2) câu ví dụ (cloze/in đậm cụm) → nghĩa.
- **Học theo câu** — mỗi item 2 thẻ: EN→VI và VI→EN (gõ đáp án, chấm sai số nhẹ).

## Dữ liệu nguồn (trong `pdf_vocabulary/`)
- `all_vocabulary_merged.json` — **dict theo unit `"1".."12"`**, mỗi unit có `items[]`. Item: `term, kind(collocation|phrase_chunk|adjectives|nouns|verbs|adverbs|word), sources[], example, example_source, definition_vi`. 1974 item, đều có đủ example + definition_vi. → mục **collocation**, sách đầu tiên.
- `1000_common_phrases.json` — **list phẳng** 857 cặp `{english, vietnamese}`, không có unit. → mục **câu**, sách đầu tiên.
- `oxford_dictionary.json` — `{_meta, entries}`. Tra theo `entries[<headword>]`: `headword, pos, ipa_uk/us, audio_uk/us, definitions[], url`. `_meta.not_found[]` liệt kê từ không có.

## Mô hình dữ liệu — PostgreSQL + JSONB (KHÔNG dùng MongoDB)
Lõi quan hệ (cho FSRS/transaction/truy vấn due) + payload JSONB (cho nội dung khác nhau giữa các sách).

```
Book(id, slug, title, mode[collocation|sentence], grouping_label, importer, source_file)
Section(id, book_id, order, label, title)        -- group chung: linh hoạt
Item(id, book_id, section_id, order, kind, term, payload JSONB)   -- id ỔN ĐỊNH
Card(id, item_id, template)                        -- 1 item sinh N thẻ; id ỔN ĐỊNH
User(id, email, password_hash)
Review(user_id, card_id, due, stability, difficulty, reps, lapses, state, last_reviewed)  -- FSRS/user×card
Dictionary(word PK, pos, ipa_uk, ipa_us, audio_uk, audio_us, definitions JSONB, url)
```

### Grouping PHẢI linh hoạt
Không hardcode "Unit". Mỗi Book khai báo `grouping_label` (`"Unit"`/`"Lesson"`/`"Part"`/none). **Section** là lớp group chung: sách có unit → mỗi unit 1 Section; sách phẳng → 1 Section mặc định hoặc tự chia bài ~20 item (`"Part 1".."Part N"`); sách khác có thể theo lesson. Đổi cách nhóm = đổi importer, **không đổi schema DB**. (Có thể thêm `parent_section_id` nullable sau nếu cần nhiều cấp — mặc định 1 cấp.)

### Linh hoạt theo sách = Importer adapter
Mỗi sách = 1 adapter trong `importers/<book_slug>.py`, đọc JSON thô → sinh Section + Item(payload) + khai báo bộ Card template. Registry map `book_slug → importer`. Field chung ra cột; field riêng theo sách vào `payload JSONB`.

### ID ỔN ĐỊNH (sống còn — đừng làm sai)
`Item.id` và `Card.id` phải **tất định** từ natural key `(book_slug, section.order, term/index, template)`. Re-import là **UPSERT theo natural key**, KHÔNG xóa-tạo-mới. Lịch sử FSRS (`Review`) gắn vào `card_id` nên re-seed không được làm mất tiến độ người học.

## Chế độ ôn & dictionary
- FSRS lập lịch **theo từng Card × User**. Thang Again/Hard/Good/Easy, phím tắt 1–4, giới hạn thẻ mới/ngày, đếm due, lưu & tiếp tục phiên.
- Thẻ câu ví dụ nên là **cloze** (khoét cụm cho người học gõ lại), không chỉ hiển thị. Khi in đậm cụm trong câu: match substring không phân biệt hoa/thường; không khớp nguyên văn thì bỏ đậm, đừng để vỡ.
- **Click vào bất kỳ từ** trong term/example/definition → tra `Dictionary` (lowercase, thử cả lemma). Có → popover (nghĩa, IPA, nút phát âm Oxford). Không có → link `https://www.oxfordlearnersdictionaries.com/definition/english/{word}`.

## Mục tiêu đo được
p95 API < 50ms, mở buổi học < 300ms (nạp cả hàng đợi 1 request + chấm lạc quan), dữ liệu cụm/câu chuẩn tuyệt đối.

## Tech stack (đã chốt)
- **Web:** React + Vite + TypeScript + Tailwind, dạng PWA. Keyboard-first.
- **API:** FastAPI (async) + SQLAlchemy 2.0 + Alembic.
- **DB:** PostgreSQL 16.
- **SRS:** py-fsrs (tối ưu tham số theo từng user).
- **Auth:** session cookie + Argon2.
- **Deploy:** 1 VPS, docker-compose.prod.
  Reverse proxy: nginx-proxy + acme-companion (HTTPS tự động, Let's Encrypt).
  App join network external `main`; set VIRTUAL_HOST + LETSENCRYPT_HOST là xong HTTPS.
  Alembic auto-migrate khi deploy.
  Backup: pg_dump chạy đêm qua container riêng.
- Không thêm Redis/Celery/K8s trừ khi chạm trần thật.

## Quy trình làm việc BẮT BUỘC (skill superpowers)
Không nhảy vào code bừa. Trước mỗi bước gọi đúng skill:
1. **using-superpowers** — skill nền, tham chiếu quy trình trước khi bắt đầu.
2. **brainstorming** — làm rõ yêu cầu, chốt kiến trúc & luồng màn hình TRƯỚC dòng code đầu tiên.
3. **writing-plans** → **executing-plans** — chia bước nhỏ rồi thực thi tuần tự.
4. **test-driven-development** — viết test trước khi code logic.
5. **systematic-debugging** — gặp lỗi tìm nguyên nhân gốc, không vá tạm.
6. **verification-before-completion** — chạy build/test THẬT trước khi báo "xong".
! Bất cứ thứ gì liên quan đến frontend, phải sử dụng skill ui-ux-pro-max
## Multi-agent — giữ context window khỏi tràn
Dự án lớn + file dữ liệu nặng (`oxford_dictionary.json` 1.4MB) → orchestrator phải gọn.
- **KHÔNG đọc trọn file dữ liệu lớn vào context.** Khảo sát bằng script (python) in ra mẫu/thống kê, hoặc giao cho subagent **Explore** (read-only) trả về tóm tắt.
- **Giao việc độc lập cho subagent** (general-purpose / Plan): viết importer 1 sách, dựng 1 component, chạy bộ test. Brief chặt + acceptance criteria rõ; subagent trả về **tóm tắt/diff**, không dump thô.
- Nhiều việc không phụ thuộc nhau → dùng skill **dispatching-parallel-agents** / **subagent-driven-development**.
- Mỗi phase lớn nên là subagent riêng với brief độc lập, báo cáo ngắn về orchestrator — tránh gom hết lịch sử vào một context.

## Quy ước
- Báo cáo trung thực: test fail nói rõ kèm output; bước bị bỏ qua thì nói.
- Commit/push chỉ khi được yêu cầu; không commit file chứa secret (`.env`).
