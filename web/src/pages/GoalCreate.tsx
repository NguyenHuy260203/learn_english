import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useCatalog, useGoalCurrent, useSetGoal } from "../api/hooks";
import { ApiError } from "../api/client";
import type { BookNode, GoalInput, SectionNode } from "../api/types";
import CardsetPicker from "../components/CardsetPicker";

type Scope = "book" | "section" | "cardset";

function clamp(n: number, lo: number, hi: number): number {
  return Math.min(Math.max(n, lo), hi);
}

export default function GoalCreate() {
  const navigate = useNavigate();
  const catalog = useCatalog();
  const goalCurrent = useGoalCurrent();
  const setGoal = useSetGoal();

  const [scope, setScope] = useState<Scope>("book");
  const [bookId, setBookId] = useState("");
  const [sectionId, setSectionId] = useState("");
  const [cardIds, setCardIds] = useState<string[]>([]);
  const [cardsetNew, setCardsetNew] = useState(0);
  const [target, setTarget] = useState(1);

  const books: BookNode[] = useMemo(
    () => catalog.data?.tracks.flatMap((t) => t.books) ?? [],
    [catalog.data],
  );
  const sections: { book: BookNode; section: SectionNode }[] = useMemo(
    () => books.flatMap((b) => b.sections.map((section) => ({ book: b, section }))),
    [books],
  );

  const suggested = goalCurrent.data?.suggested_target ?? 0;

  const newRemaining: number | undefined =
    scope === "book"
      ? books.find((b) => b.id === bookId)?.new_count
      : scope === "section"
        ? sections.find((x) => x.section.id === sectionId)?.section.new_count
        : cardIds.length > 0
          ? cardsetNew // hand-pick cap = count of selected cards that are new
          : undefined;

  // Pre-fill target when the scope's new-remaining changes.
  useEffect(() => {
    if (newRemaining && newRemaining > 0) {
      setTarget(clamp(suggested || newRemaining, 1, newRemaining));
    }
  }, [newRemaining, suggested]);

  if (catalog.isPending || goalCurrent.isPending) {
    return <p className="p-6 text-gray-500">Đang tải…</p>;
  }
  if (catalog.isError || goalCurrent.isError) {
    return (
      <main className="mx-auto max-w-md p-6">
        <p role="alert" className="text-red-600">Không tải được dữ liệu. Vui lòng thử lại.</p>
        <Link to="/" className="mt-3 inline-block text-blue-700 underline">Về trang chủ</Link>
      </main>
    );
  }

  const completed = setGoal.error instanceof ApiError && setGoal.error.status === 409;

  function onTargetChange(v: string) {
    const n = parseInt(v, 10);
    const cap = newRemaining && newRemaining > 0 ? newRemaining : 1;
    setTarget(Number.isNaN(n) ? 1 : clamp(n, 1, cap));
  }

  const canSubmit =
    newRemaining != null &&
    newRemaining > 0 &&
    target >= 1 &&
    (scope === "book"
      ? !!bookId
      : scope === "section"
        ? !!sectionId
        : cardIds.length > 0);

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!canSubmit) return;
    const scope_ref =
      scope === "book"
        ? { book_id: bookId }
        : scope === "section"
          ? { section_id: sectionId }
          : { card_ids: cardIds };
    const body: GoalInput = { scope_type: scope, scope_ref, target_new_cards: target };
    setGoal.mutate(body, { onSuccess: () => navigate("/") });
  }

  return (
    <main className="mx-auto max-w-md p-6">
      <h1 className="mb-1 text-2xl font-bold">Đặt mục tiêu tuần</h1>
      <p className="mb-4 text-gray-600">Chọn phạm vi và số thẻ mới bạn muốn học tuần này.</p>

      {completed && (
        <p role="alert" className="mb-4 rounded bg-green-50 p-3 text-green-800">
          Mục tiêu tuần này đã hoàn thành. Hãy quay lại tuần sau nhé.{" "}
          <Link to="/" className="underline">Về trang chủ</Link>
        </p>
      )}

      <form onSubmit={submit} className="flex flex-col gap-4">
        <fieldset>
          <legend className="mb-2 font-semibold">Phạm vi mục tiêu</legend>
          <div className="flex flex-col gap-1">
            <label className="flex items-center gap-2">
              <input type="radio" name="scope" checked={scope === "book"} onChange={() => setScope("book")} />
              Theo sách
            </label>
            <label className="flex items-center gap-2">
              <input type="radio" name="scope" checked={scope === "section"} onChange={() => setScope("section")} />
              Theo phần
            </label>
            <label className="flex items-center gap-2">
              <input type="radio" name="scope" checked={scope === "cardset"} onChange={() => setScope("cardset")} />
              Tự chọn thẻ
            </label>
          </div>
        </fieldset>

        {scope === "book" && (
          <label className="flex flex-col gap-1">
            <span className="font-medium">Chọn sách</span>
            <select
              value={bookId}
              onChange={(e) => setBookId(e.target.value)}
              className="rounded border p-2"
            >
              <option value="">— chọn sách —</option>
              {books.map((b) => (
                <option key={b.id} value={b.id}>{b.title}</option>
              ))}
            </select>
          </label>
        )}

        {scope === "section" && (
          <label className="flex flex-col gap-1">
            <span className="font-medium">Chọn phần</span>
            <select
              value={sectionId}
              onChange={(e) => setSectionId(e.target.value)}
              className="rounded border p-2"
            >
              <option value="">— chọn phần —</option>
              {sections.map(({ book, section }) => (
                <option key={section.id} value={section.id}>
                  {book.title} · {section.label} — {section.title}
                </option>
              ))}
            </select>
          </label>
        )}

        {scope === "cardset" && (
          <CardsetPicker
            onChange={(ids, n) => {
              setCardIds(ids);
              setCardsetNew(n);
            }}
          />
        )}

        {newRemaining === 0 ? (
          <p role="alert" className="text-amber-700">Phạm vi này không còn thẻ mới</p>
        ) : newRemaining != null ? (
          <>
            <p className="text-gray-700">Còn {newRemaining} thẻ mới trong phạm vi.</p>
            <label className="flex flex-col gap-1">
              <span className="font-medium">Số thẻ mới mục tiêu</span>
              <input
                type="number"
                min={1}
                max={newRemaining}
                value={target}
                onChange={(e) => onTargetChange(e.target.value)}
                className="rounded border p-2"
              />
            </label>
          </>
        ) : null}

        {setGoal.isError && !completed && (
          <p role="alert" className="text-red-600">Đã xảy ra lỗi, vui lòng thử lại.</p>
        )}

        <div className="flex items-center gap-3">
          <button
            type="submit"
            disabled={!canSubmit || setGoal.isPending}
            className="rounded bg-blue-600 px-4 py-2 text-white focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 disabled:opacity-50"
          >
            Đặt mục tiêu
          </button>
          <Link to="/" className="text-blue-700 underline">Hủy</Link>
        </div>
      </form>
    </main>
  );
}
