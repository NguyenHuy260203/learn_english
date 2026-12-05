import { Link } from "react-router-dom";
import { useCounts } from "../api/hooks";

const focus = "focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 focus-visible:ring-offset-2";

export default function DueTodayCard() {
  const { data, isPending, isError } = useCounts();

  if (isPending) return <p className="p-4 text-gray-500">Đang tải…</p>;
  if (isError || !data) {
    return (
      <section className="rounded-lg border p-4" aria-label="Ôn hôm nay">
        <p role="alert" className="text-red-600">Không tải được số thẻ đến hạn.</p>
      </section>
    );
  }

  const due = data.due_now ?? 0;
  const fresh = data.new_remaining_today ?? 0;

  return (
    <section className="rounded-lg border bg-blue-50 p-4" aria-label="Ôn hôm nay">
      {due > 0 ? (
        <Link
          to="/review"
          className={`inline-block rounded bg-blue-600 px-4 py-3 text-lg font-semibold text-white ${focus}`}
        >
          Ôn {due} thẻ đến hạn hôm nay
        </Link>
      ) : (
        <p className="text-gray-700">Không có thẻ nào đến hạn. Nghỉ ngơi nhé!</p>
      )}
      <p className="mt-2 text-sm text-gray-600">{fresh} thẻ mới hôm nay</p>
      {due === 0 && fresh > 0 && (
        <Link to="/review" className={`mt-2 inline-block text-blue-700 underline ${focus}`}>
          Học thẻ mới
        </Link>
      )}
    </section>
  );
}
