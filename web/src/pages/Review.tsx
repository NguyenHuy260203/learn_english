import { useCallback, useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useGrade, useQueue, useSuspend } from "../api/hooks";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Skeleton } from "../components/ui/Skeleton";
import { CardView } from "../review/CardView";
import type { Rating } from "../review/GradeBar";

const HOME = (
  <Link
    to="/"
    className="font-medium text-primary-700 underline decoration-primary-300 underline-offset-4 transition-colors hover:text-primary-800"
  >
    Về trang chủ
  </Link>
);

/** Inline SVG (no emoji) for the empty-queue state. */
function EmptyIcon() {
  return (
    <span
      className="flex h-12 w-12 items-center justify-center rounded-xl bg-slate-100 text-slate-400"
      aria-hidden="true"
    >
      <svg
        width="24"
        height="24"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M3 13.5l3.3-7A2 2 0 0 1 8.1 5.4h7.8a2 2 0 0 1 1.8 1.1l3.3 7" />
        <path d="M3 13.5V18a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-4.5" />
        <path d="M3 13.5h5l1.5 2h5l1.5-2h5" />
      </svg>
    </span>
  );
}

/** Inline SVG check-circle for the session-done state. */
function DoneIcon() {
  return (
    <span
      className="flex h-12 w-12 items-center justify-center rounded-xl bg-primary-50 text-primary-700"
      aria-hidden="true"
    >
      <svg
        width="24"
        height="24"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <circle cx="12" cy="12" r="9" />
        <path d="M8.5 12.5l2.5 2.5 4.5-5" />
      </svg>
    </span>
  );
}

export default function Review() {
  const [params] = useSearchParams();
  const book = params.get("book") ?? undefined;
  const section = params.get("section") ?? undefined;
  const group = params.get("group") ?? undefined;
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  // Resume: drop any cached queue BEFORE useQueue subscribes (staleTime is Infinity), so a
  // second visit never renders a stale, already-graded card; it shows loading until the
  // fresh fetch lands. Lazy initializer = runs once, before the first render commits.
  useState(() => queryClient.removeQueries({ queryKey: ["queue"] }));
  const { data, isPending, isError, refetch } = useQueue({ book, section, group });
  const grade = useGrade().mutate;
  const suspend = useSuspend().mutate;
  const [index, setIndex] = useState(0);
  // Undo support: remember what the last completed action was so the undo button only
  // offers going back after a GRADE (a suspended card must not be re-shown).
  const [lastAction, setLastAction] = useState<"grade" | "suspend" | null>(null);
  const [saveFailed, setSaveFailed] = useState(false);
  const [suspendFailed, setSuspendFailed] = useState(false);

  // A new queue can replace the card list; restart from the top of the new queue.
  const cards = data?.cards;
  useEffect(() => {
    setIndex(0);
  }, [cards]);

  const card = cards?.[index];
  const cardId = card?.card_id;
  // TRADEOFF (double-grade, accepted for v1): undo only moves the user back to the previous
  // card; when they pick an option again, the FE POSTs /api/review/grade a SECOND time for
  // that card. FSRS receives 2 grades in quick succession — the last rating wins the final
  // schedule, which matches the goal "update the study time of the old card". Accepted costs:
  // reps +1 and 2 ReviewLog rows; NO server-side undo endpoint (avoids the complexity of
  // reverting score/goal when the first grade awards a new card).
  const onGrade = useCallback(
    (rating: Rating) => {
      if (!cardId) return;
      grade({ card_id: cardId, rating }, { onError: () => setSaveFailed(true) });
      setLastAction("grade");
      setIndex((i) => i + 1); // optimistic: never awaits, never rolled back
    },
    [cardId, grade],
  );

  // Suspend ("Biết rồi"): POST /review/suspend, then advance optimistically — NO rating is
  // sent and the daily goal is untouched. On failure the card stays (no advance) so the
  // user can retry instead of losing the card silently.
  const onSuspend = useCallback(() => {
    if (!cardId) return;
    setSuspendFailed(false);
    suspend({ card_id: cardId }, {
      onError: () => setSuspendFailed(true),
      // Only mark the action done AFTER success: a failed suspend keeps the card (no
      // advance) and must not hide the undo button for the previous graded card.
      onSuccess: () => {
        setLastAction("suspend"); // undo stays hidden: a suspended card must not be re-shown
        setIndex((i) => i + 1);
      },
    });
  }, [cardId, suspend]);

  if (isPending)
    return (
      <div className="mx-auto max-w-2xl p-6">
        <div role="status" className="space-y-4">
          <div className="flex items-center justify-between">
            <Skeleton className="h-5 w-14" />
            <Skeleton className="h-5 w-20 rounded-full" />
          </div>
          <Skeleton className="h-72 w-full rounded-2xl" />
          <span className="sr-only">Đang tải thẻ…</span>
        </div>
      </div>
    );

  if (isError || !data)
    return (
      <div className="mx-auto max-w-2xl p-6">
        <div role="alert" className="flex flex-col items-start gap-3 rounded-2xl border border-red-200 bg-red-50 p-6">
          <p className="font-medium text-red-800">Không tải được thẻ.</p>
          <div className="flex items-center gap-3">
            <Button variant="secondary" size="sm" onClick={() => void refetch()}>
              Thử lại
            </Button>
            {HOME}
          </div>
        </div>
      </div>
    );

  if (data.cards.length === 0)
    return (
      <div className="mx-auto max-w-2xl p-6">
        <Card className="flex flex-col items-center gap-3 p-10 text-center">
          <EmptyIcon />
          <p className="font-medium text-slate-700">Không có thẻ để ôn</p>
          {HOME}
        </Card>
      </div>
    );

  const notice = saveFailed && (
    <p
      role="status"
      className="rounded-lg bg-amber-50 p-3 text-sm text-amber-800 ring-1 ring-inset ring-amber-200"
    >
      Chưa lưu được điểm — thẻ sẽ ôn lại sau
    </p>
  );

  const suspendNotice = suspendFailed && (
    <p
      role="status"
      className="rounded-lg bg-amber-50 p-3 text-sm text-amber-800 ring-1 ring-inset ring-amber-200"
    >
      Chưa suspend được thẻ — vui lòng thử lại
    </p>
  );

  if (!card) {
    // Session done. The LAST graded card is still re-gradable here (undo) — without this,
    // the final card of a session could never be corrected. A suspended last card keeps
    // undo hidden (lastAction === "suspend"), same rule as mid-session.
    const canUndo = index > 0 && lastAction === "grade";
    return (
      <div className="mx-auto max-w-2xl p-6">
        <Card className="flex animate-fade-up flex-col items-center gap-3 p-10 text-center">
          <DoneIcon />
          <p className="text-lg font-semibold text-slate-900">Đã ôn xong {data.cards.length} thẻ</p>
          {notice}
          {canUndo && (
            <Button
              variant="secondary"
              size="sm"
              data-testid="undo-card"
              aria-label="Quay lại thẻ trước để chấm lại"
              onClick={() => {
                setLastAction(null);
                setIndex((i) => i - 1);
              }}
            >
              Quay lại thẻ trước
            </Button>
          )}
          {HOME}
        </Card>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-2xl space-y-4 p-6">
      <div className="flex items-center justify-between text-sm">
        <span className="font-semibold text-primary-700">
          {index + 1}/{data.cards.length}
        </span>
        <div className="flex items-center gap-3">
          <Badge tone="gray">Đến hạn: {data.due_count}</Badge>
          {index > 0 && lastAction === "grade" && (
            <Button
              variant="ghost"
              size="sm"
              data-testid="undo-card"
              aria-label="Quay lại thẻ trước để chấm lại"
              onClick={() => {
                setLastAction(null);
                setIndex((i) => i - 1);
              }}
            >
              Quay lại thẻ trước
            </Button>
          )}
          <Button
            variant="ghost"
            size="sm"
            data-testid="exit-review"
            aria-label="Thoát phiên ôn — quay về trang chủ"
            onClick={() => navigate("/")}
          >
            Thoát
          </Button>
        </div>
      </div>
      {notice}
      {suspendNotice}
      <Card className="p-6">
        {/* key re-triggers the fade-up on every card swap (cards remount by card_id). */}
        <div key={card.card_id} className="animate-fade-up">
          <CardView card={card} onGrade={onGrade} onSuspend={onSuspend} />
        </div>
      </Card>
    </div>
  );
}
