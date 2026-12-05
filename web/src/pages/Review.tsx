import { useCallback, useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";
import { useGrade, useQueue } from "../api/hooks";
import { CardView } from "../review/CardView";
import type { Rating } from "../review/GradeBar";

const HOME = (
  <Link to="/" className="text-blue-600 underline">
    Về trang chủ
  </Link>
);

export default function Review() {
  const [params] = useSearchParams();
  const book = params.get("book") ?? undefined;
  const section = params.get("section") ?? undefined;
  const queryClient = useQueryClient();
  // Resume: drop any cached queue BEFORE useQueue subscribes (staleTime is Infinity), so a
  // second visit never renders a stale, already-graded card; it shows loading until the
  // fresh fetch lands. Lazy initializer = runs once, before the first render commits.
  useState(() => queryClient.removeQueries({ queryKey: ["queue"] }));
  const { data, isPending, isError, refetch } = useQueue({ book, section });
  const grade = useGrade().mutate;
  const [index, setIndex] = useState(0);
  const [saveFailed, setSaveFailed] = useState(false);

  // A new queue can replace the card list; restart from the top of the new queue.
  const cards = data?.cards;
  useEffect(() => {
    setIndex(0);
  }, [cards]);

  const card = cards?.[index];
  const cardId = card?.card_id;
  const onGrade = useCallback(
    (rating: Rating) => {
      if (!cardId) return;
      grade({ card_id: cardId, rating }, { onError: () => setSaveFailed(true) });
      setIndex((i) => i + 1); // optimistic: never awaits, never rolled back
    },
    [cardId, grade],
  );

  if (isPending) return <p className="p-6 text-gray-500">Đang tải thẻ…</p>;
  if (isError || !data)
    return (
      <div role="alert" className="space-y-2 p-6">
        <p>Không tải được thẻ.</p>
        <button type="button" onClick={() => void refetch()} className="mr-3 rounded bg-blue-600 px-3 py-1 text-white">
          Thử lại
        </button>
        {HOME}
      </div>
    );

  if (data.cards.length === 0)
    return (
      <div className="space-y-2 p-6">
        <p>Không có thẻ để ôn</p>
        {HOME}
      </div>
    );

  const notice = saveFailed && (
    <p role="status" className="rounded bg-yellow-50 p-2 text-sm text-yellow-800">
      Chưa lưu được điểm — thẻ sẽ ôn lại sau
    </p>
  );

  if (!card)
    return (
      <div className="space-y-2 p-6">
        <p>Đã ôn xong {data.cards.length} thẻ</p>
        {notice}
        {HOME}
      </div>
    );

  return (
    <div className="mx-auto max-w-2xl space-y-4 p-6">
      <div className="flex justify-between text-sm text-gray-500">
        <span>
          {index + 1}/{data.cards.length}
        </span>
        <span>Đến hạn: {data.due_count}</span>
      </div>
      {notice}
      <CardView card={card} onGrade={onGrade} />
    </div>
  );
}
