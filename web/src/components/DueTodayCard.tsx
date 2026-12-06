import { Link } from "react-router-dom";
import { useCounts } from "../api/hooks";
import { Card } from "./ui/Card";
import { Skeleton } from "./ui/Skeleton";

/** CTA styled exactly like Button variant="primary" size="lg", but as a real <a> (no nested interactive). */
const ctaClasses =
  "inline-flex select-none items-center justify-center gap-2 rounded-xl bg-primary-700 px-6 text-base font-semibold text-white transition-all duration-200 hover:bg-primary-800 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-600 focus-visible:ring-offset-2 h-12 w-full sm:w-auto";

export default function DueTodayCard() {
  const { data, isPending, isError } = useCounts();

  if (isPending)
    return (
      <Card role="status" aria-label="Ôn hôm nay" className="p-5 sm:p-6">
        <Skeleton className="h-12 w-full" />
        <p className="sr-only">Đang tải…</p>
      </Card>
    );
  if (isError || !data) {
    return (
      <Card className="p-5 sm:p-6" aria-label="Ôn hôm nay">
        <p role="alert" className="text-red-600">
          Không tải được số thẻ đến hạn.
        </p>
      </Card>
    );
  }

  const due = data.due_now ?? 0;
  const fresh = data.new_remaining_today ?? 0;

  return (
    <Card
      hover
      aria-label="Ôn hôm nay"
      className="animate-fade-up bg-gradient-to-br from-primary-50 to-white p-5 sm:p-6"
    >
      {due > 0 ? (
        <Link to="/review" className={ctaClasses}>
          Ôn {due} thẻ đến hạn hôm nay
        </Link>
      ) : (
        <p className="text-slate-700">Không có thẻ nào đến hạn. Nghỉ ngơi nhé!</p>
      )}
      <p className="mt-3 text-sm text-slate-600">{fresh} thẻ mới hôm nay</p>
      {due === 0 && fresh > 0 && (
        <Link
          to="/review"
          className="mt-2 inline-block font-semibold text-primary-700 underline underline-offset-4 hover:text-primary-800"
        >
          Học thẻ mới
        </Link>
      )}
    </Card>
  );
}
