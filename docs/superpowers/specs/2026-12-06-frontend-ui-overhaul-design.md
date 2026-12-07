# Frontend UI Overhaul — Short Design (2026-12-06)

## Intent & Why
UI hiện tại là Tailwind mặc định không token: mọi page "border + gray", không màu thương hiệu,
không transition, loading là chữ "Đang tải…". Refactor toàn bộ surface UI cho đẹp và mượt hơn
**mà không đổi bất kỳ logic, API call, route hay behavior nào**.

## Goals
- Design token tập trung: palette + typography + spacing trong `tailwind.config.js` + `index.css`.
- Đồng bộ màu thương hiệu: teal `#0D9488` (primary) + orange `#EA580C` (accent CTA), font
  **Plus Jakarta Sans** (theo design-system search của skill ui-ux-pro-max, Flat Design style).
- Mượt: transition 150–200ms, hover states, skeleton loading thay chữ "Đang tải…", card shadow
  + hover lift, focus ring nhất quán, `prefers-reduced-motion` được tôn trọng.
- Accessibility giữ nguyên tiêu chuẩn hiện có (contrast 4.5:1, focus-visible, aria-label hiện có).

## Non-goals / Anti-goals
- Không dark mode (chốt light mode).
- Không thêm thư viện UI (không shadcn/radix) — giữ Tailwind thuần.
- Không đổi logic/hooks/API/test semantics. Không đổi text tiếng Việt đang được test assert.
- Không commit/push (theo CLAUDE.md — chỉ khi được yêu cầu).

## Approaches đã cân nhắc
1. **Token overhaul + polish toàn bộ (CHỌN)** — nhất quán mọi trang, chi phí vừa.
2. Token + dark mode — bỏ vì tăng gấp đôi surface kiểm contrast, user chọn light only.
3. Polish lẻ 3 trang chính — bỏ vì UI lệch nhau giữa các trang còn lại.

## Scope (files)
- `web/tailwind.config.js`, `web/src/index.css` — token + font + base styles + keyframes.
- Shared UI primitives mới: `web/src/components/ui/Button.tsx`, `Card.tsx`, `Badge.tsx`,
  `Input.tsx`, `Skeleton.tsx` (dùng chung, không đổi behavior của caller).
- Pages: Home, Login, Register, Onboarding, Profile, GoalCreate, Review.
- Components: BrowseTree, DueTodayCard, GoalCard, CardsetPicker.
- Review: GradeBar, CardView, 5 card types (TermDef, Cloze, EnVi, ViEn, Typed).

## Verification
- `npm run test` (vitest) — toàn bộ suite phải xanh như trước.
- `npm run build` (tsc + vite build) — phải pass.
- Kiểm visual bằng chạy dev server + browser nếu cần.
