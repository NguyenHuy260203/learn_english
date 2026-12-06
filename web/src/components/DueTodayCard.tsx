import { Link } from "react-router-dom";
import { useCounts } from "../api/hooks";
import { Card } from "./ui/Card";
import { Skeleton } from "./ui/Skeleton";

/** CTA styled exactly like Button variant="primary" size="lg", but as a real <a> (no nested interactive). */
const ctaClasses =
  "inline-flex select-none items-center justify-center gap-2 rounded-xl bg-primary-700 px-6 text-base font-semibold text-white transition-all duration-200 hover:bg-primary-800 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-600 focus-visible:ring-offset-2 h-12 w-full sm:w-auto";

/** Inline SVG flame (no emoji) for the daily streak. */
function FlameIcon() {
  return (
    <svg
      className="h-4 w-4 text-orange-500"
      viewBox="0 0 24 24"
      fill="currentColor"
      aria-hidden="true"
    >
      <path d="M12 2c.5 3.5-1.5 5-3 7-1.6 2.1-2.5 4-2.5 6A5.5 5.5 0 0 0 12 20.5 5.5 5.5 0 0 0 17.5 15c0-1.3-.4-2.6-1.1-3.8-.4 1-1 1.6-1.9 1.8.6-2.6-.3-6.2-2.5-11z" />
    </svg>
  );
}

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
  const reviewsToday = data.reviews_today ?? 0;
  const dailyTarget = data.daily_target ?? 0;
  const dailyMet = data.daily_met ?? false;
  const streakDays = data.streak_days ?? 0;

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

      {dailyTarget > 0 && (
        <div className="mt-4 rounded-xl border border-slate-200 bg-white/70 p-3" data-testid="daily-goal">
          {dailyMet ? (
            <p className="font-semibold text-primary-800">
              Đã đạt mục tiêu — học tiếp tự do!
            </p>
          ) : (
            <p className="text-slate-700">
              Hôm nay:{" "}
              <strong className="font-bold text-slate-900">
                {reviewsToday}/{dailyTarget} thẻ
              </strong>{" "}
              <span aria-hidden="true" className="text-primary-700">
                ✓
              </span>
              <span className="sr-only">đã ôn</span>
            </p>
          )}
          <progress
            className="my-2 w-full"
            max={dailyTarget}
            value={Math.min(reviewsToday, dailyTarget)}
            aria-label="Tiến độ mục tiêu hôm nay"
          />
          {streakDays > 0 && (
            <p className="flex items-center gap-1 text-sm text-slate-600">
              <FlameIcon />
              <span>{streakDays} ngày liên tiếp</span>
            </p>
          )}
        </div>
      )}
    </Card>
  );
}
