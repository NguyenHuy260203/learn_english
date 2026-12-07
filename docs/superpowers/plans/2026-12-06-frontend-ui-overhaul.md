# Frontend UI Overhaul — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Nâng cấp toàn bộ surface UI (7 pages, 4 components, review cards) sang design system teal/orange + Plus Jakarta Sans, token tập trung, micro-interactions mượt — không đổi logic/API/test semantics.

**Architecture:** Tailwind theme extension + CSS variables cho token; primitive components (`Button`, `Card`, `Badge`, `Input`, `Skeleton`) dùng chung; mỗi page/component refactor className-only, giữ nguyên logic/hooks/props/text được test assert.

**Tech Stack:** React + Vite + TS + Tailwind, không thêm dependency mới.

**Spec:** `docs/superpowers/specs/2026-12-06-frontend-ui-overhaul-design.md`

## Global Constraints
- Không thêm dependency mới (npm install bị cấm).
- Không đổi logic/hooks/API/route/test semantics. Không đổi text tiếng Việt được test assert (kiểm tra test file tương ứng trước khi đổi text).
- Transition 150–200ms, `prefers-reduced-motion` respected, contrast 4.5:1, focus-visible ring.
- Màu phải đi qua token — không dùng raw hex trong component.
- Font: nạp qua `<link rel="preconnect">` + `<link ... display=swap>` trong `index.html` (KHÔNG `@import` CSS — render-blocking); fallback stack `system-ui, sans-serif` phải đẹp khi font chưa load.
- Skeleton loading: bọc `role="status"` + aria-label "Đang tải…"; giữ text "Đang tải…" dạng sr-only.
- Empty states ("Chưa có sách nào", "Không có thẻ để ôn", "Phần này chưa có thẻ"): icon SVG + message + action link, không để text trơn.
- Entrance motion: `animate-fadeUp` 200–300ms cho nội dung page/card (CSS-only), skip khi `prefers-reduced-motion`.
- Touch target web ≥ 24px (WCAG target size); GradeBar giữ py đủ cỡ.

## Review Focus
- Skeleton phải giữ nguyên text "Đang tải…" (dạng sr-only) để test không vỡ.
- GradeBar: giữ nguyên `role="group"` aria-label="Chấm điểm", kbd rating, keyboard 1–4.
- TypedCard: giữ `aria-label`, `autoFocus`, form submit, data-testid.
- CardsetPicker: giữ aria-label động `${it.term} · ${c.template}` trên checkbox.
- Contrast badge amber/green trên nền mới ≥ 4.5:1.

---

## Task 1: Design tokens + primitives

**Files:**
- Modify: `web/tailwind.config.js`, `web/src/index.css`
- Create: `web/src/components/ui/Button.tsx`, `Card.tsx`, `Badge.tsx`, `Input.tsx`, `Skeleton.tsx`

**Interfaces (Produces):**
- `Button({ variant = "primary", size = "md", className, ...props }: ButtonHTMLAttributes & { variant?: "primary"|"secondary"|"ghost"|"danger"; size?: "sm"|"md"|"lg" })`
- `Card({ className, ...props }: HTMLAttributes<HTMLDivElement>)` — nền trắng rounded-2xl border shadow-sm.
- `Badge({ tone = "gray", children }: { tone?: "amber"|"green"|"teal"|"red"|"gray" } & HTMLAttributes<HTMLSpanElement>)`
- `Input({ className, ...props }: InputHTMLAttributes<HTMLInputElement>)`
- `Skeleton({ className }: { className?: string })`

Steps:
- [ ] Run baseline: `npm run test -- --run` trong `web/` — Expected: pass (ghi lại số test).
- [ ] `tailwind.config.js`: extend `colors` (primary teal 50–900, accent orange 50–900, semantic surface/muted/border), `fontFamily.sans` = Plus Jakarta Sans + fallback, `keyframes` fadeUp/shimmer/pop, `animation` tương ứng.
- [ ] `index.html`: thêm `preconnect` fonts.googleapis.com/gstatic + `<link>` stylesheet Plus Jakarta Sans `display=swap` (bỏ ý định `@import`).
- [ ] `index.css`: `@layer base` body bg `#F8FAFC` + heading tracking; `@layer components` `.card-hover`, `.focus-ring`, progress bar styling (`progress::-webkit-progress-bar/-value` + `::-moz-progress-bar` màu primary); `@media (prefers-reduced-motion: reduce)` tắt animation/transition.
- [ ] Viết 5 primitives đúng Interfaces trên; Button: transition-all duration-200, active:scale-[0.98], focus-ring mọi variant; Skeleton dùng keyframes shimmer.
- [ ] Verify: `npm run test -- --run` xanh như baseline; `npm run build` exit 0.
- [ ] Commit: `git add web/tailwind.config.js web/src/index.css web/src/components/ui && git commit -m "feat(web): design tokens + UI primitives"`

## Task 2: Home + Dashboard components

**Files:** `web/src/pages/Home.tsx`, `web/src/components/DueTodayCard.tsx`, `web/src/components/GoalCard.tsx`, `web/src/components/BrowseTree.tsx`

**Interfaces (Consumes):** Task 1 primitives + tokens.

- [ ] Home: header SVG logo mark inline (book/sparkles SVG, KHÔNG emoji) + title "Trang chủ"; nav "Hồ sơ"/"Đăng xuất" → `Button variant="ghost" size="sm"`; main giữ max-w-3xl + thứ tự DueTodayCard → GoalCard → BrowseTree; page title `text-3xl tracking-tight`.
- [ ] DueTodayCard: `Card` nền gradient `from-primary-50 to-white`; CTA "Ôn {due} thẻ đến hạn hôm nay" → `Button variant="primary" size="lg"`; "Học thẻ mới" → link text-primary-700 underline. Giữ nguyên hooks, điều kiện render, aria-label="Ôn hôm nay", toàn bộ text tiếng Việt.
- [ ] GoalCard: `Card`; progress → styled `<progress>` (CSS đã ở Task 1); reminder → amber-50/amber-200/amber-800; "Sửa mục tiêu"/"Đặt mục tiêu tuần" giữ text. Giữ hooks + aria-label="Mục tiêu tuần" + toàn bộ text.
- [ ] BrowseTree: section rows → hover + chevron-right SVG; Badge tone amber(đến hạn)/green(mới), sr-only text giữ nguyên; track title `text-lg font-bold`. Giữ href format + aria-label="Duyệt sách". Empty "Chưa có sách nào." → icon SVG inbox + message + link `/goal`.
- [ ] Verify: `npm run test -- --run` xanh; commit `feat(web): restyle Home + dashboard components`

## Task 3: Auth pages (Login, Register, Onboarding)

**Files:** `web/src/pages/Login.tsx`, `web/src/pages/Register.tsx`, `web/src/pages/Onboarding.tsx`

**Interfaces (Consumes):** Task 1 primitives.

- [ ] Login + Register: bọc form trong `Card` (max-w-sm centered, mt lớn), heading `text-3xl tracking-tight`, inputs → `Input`, submit → `Button variant="primary"` full-width; error `role="alert"` giữ nguyên text + vị trí.
- [ ] Onboarding: pace buttons → card-style: selected = `border-primary-600 bg-primary-50 ring-1 ring-primary-600`, unselected = hover:border-primary-200; desc muted, hint text-primary-700; error giữ nguyên.
- [ ] Verify: `npm run test -- --run` xanh; commit `feat(web): restyle auth pages`

## Task 4: Review flow (Review, GradeBar, cards)

**Files:** `web/src/pages/Review.tsx`, `web/src/review/GradeBar.tsx`, `web/src/review/CardView.tsx`, `web/src/review/cards/TypedCard.tsx`, `web/src/review/cards/TermDefCard.tsx`, ClozeCard/EnViCard/ViEnCard (className-only)

**Interfaces (Consumes):** Task 1 primitives.

- [ ] Review: wrap CardView trong `Card`; header "N/M" → font-semibold text-primary-700, "Đến hạn: N" → `Badge tone="gray"`; loading → `Skeleton` card bọc `role="status"`; error retry → `Button variant="secondary" size="sm"`. Empty "Không có thẻ để ôn" → icon + message + link Về trang chủ. GIỮ NGUYÊN: useQueue/useGrade logic, optimistic index, `useState(() => queryClient.removeQueries(...))`, saveFailed notice (→ amber bar), text "Đã ôn xong N thẻ"/"Không có thẻ để ôn", HOME link.
- [ ] GradeBar: 4 buttons rounded-xl py-2.5, giữ semantic tone Again=red/Hard=orange/Good=green/Easy=blue tokenized, kbd chip `bg-white/60`; GIỮ NGUYÊN role="group", kbd rating, labels, Rating type, useEffect keyboard 1–4.
- [ ] TypedCard: input underline → border-primary-500 focus:border-primary-600; "Kiểm tra" → `Button variant="primary"`; hint ✓/✗ → green-700/red-700; GIỮ NGUYÊN aria-label, autoFocus, data-testid, hint text.
- [ ] TermDefCard: "Hiện đáp án" → `Button variant="primary"`; kind/sources → text muted; GIỮ NGUYÊN data-testid front/answer/kind/sources, ClickableText, revealed flow.
- [ ] ClozeCard/EnViCard/ViEnCard: className-only (thêm tracking/spacing nếu cần), không đổi structure.
- [ ] Verify: `npm run test -- --run` xanh; commit `feat(web): restyle review flow`

## Task 5: Profile + GoalCreate + CardsetPicker + Dictionary popover

**Files:** `web/src/pages/Profile.tsx`, `web/src/pages/GoalCreate.tsx`, `web/src/components/CardsetPicker.tsx`, `web/src/dictionary/WordPopover.tsx`, `web/src/dictionary/ClickableText.tsx`

**Interfaces (Consumes):** Task 1 primitives.

- [ ] Profile: pace cards như Onboarding (selected = primary ring + bg-primary-50); stats section → `Card` với 2 stat blocks (Điểm, Chuỗi) `text-2xl font-bold text-primary-700`; "Nhịp hiện tại: X" giữ nguyên text; error giữ nguyên.
- [ ] GoalCreate: scope radio group → card-style radios (selected = primary ring); selects → Input-like styled select; number input → `Input`; submit → `Button variant="primary"`; amber "không còn thẻ mới" → amber bar; completed notice → green bar; error `role="alert"` giữ nguyên text.
- [ ] CardsetPicker: section select → styled select; "Chọn tất cả thẻ mới" → `Button variant="secondary" size="sm"`; item rows → hover + checkbox `accent-primary-600`; "mới" badge → `Badge tone="green"`. GIỮ NGUYÊN aria-label động, onChange flow, onChange([], 0) khi đổi section.
- [ ] WordPopover: `rounded-xl shadow-xl border` (nền trắng), defs list-disc muted, audio buttons → `Button variant="secondary" size="sm"`; GIỮ NGUYÊN role="dialog", Escape/mousedown close, fallback URL logic, playAudio.
- [ ] ClickableText: word buttons hover:bg-primary-50, focus ring tokenized; giữ word-splitting regex + toggle logic.
- [ ] Verify: `npm run test -- --run` full suite xanh (số test = baseline); `npm run build` exit 0; commit `feat(web): restyle profile, goals, picker, dictionary popover`

## Final verification
- Full vitest suite xanh, tổng số test bằng baseline.
- `npm run build` exit 0.
- (Tùy chọn) Chạy dev server và soi vài trang bằng browser.
