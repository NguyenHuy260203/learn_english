import { Link } from "react-router-dom";
import { useGoalCurrent } from "../api/hooks";
import { Card } from "./ui/Card";
import { Skeleton } from "./ui/Skeleton";

export default function GoalCard() {
  const { data, isPending, isError } = useGoalCurrent();

  if (isPending)
    return (
      <Card role="status" aria-label="Mục tiêu tuần" className="p-5 sm:p-6">
        <Skeleton className="h-4 w-32" />
        <Skeleton className="mt-3 h-2 w-full" />
        <p className="sr-only">Đang tải…</p>
      </Card>
    );
  if (isError || !data)
    return (
      <Card className="p-5 sm:p-6">
        <p role="alert" className="text-red-600">
          Không tải được mục tiêu tuần.
        </p>
      </Card>
    );

  const { goal, reminder, points_total, streak } = data;

  return (
    <Card hover aria-label="Mục tiêu tuần" className="animate-fade-up p-5 sm:p-6">
      <h3 className="mb-3 text-lg font-bold text-slate-900">Mục tiêu tuần</h3>
      {goal ? (
        <div className="mb-3">
          <p className="text-slate-700">
            Thẻ mới tuần này:{" "}
            <strong className="font-bold text-slate-900">
              {goal.achieved_new_cards}/{goal.target_new_cards}
            </strong>
          </p>
          <progress
            className="my-2 w-full"
            max={goal.target_new_cards || 1}
            value={goal.achieved_new_cards}
            aria-label="Tiến độ thẻ mới"
          />
          <Link
            to="/goal"
            className="text-sm font-semibold text-primary-700 underline underline-offset-4 hover:text-primary-800"
          >
            Sửa mục tiêu
          </Link>
        </div>
      ) : (
        reminder && (
          <p className="mb-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-amber-800">
            Bạn chưa đặt mục tiêu tuần này.{" "}
            <Link
              to="/goal"
              className="font-semibold underline underline-offset-2 hover:text-amber-900"
            >
              Đặt mục tiêu tuần
            </Link>{" "}
            để giữ nhịp học.
          </p>
        )
      )}
      <div className="flex flex-wrap gap-x-6 gap-y-1 text-slate-700">
        <p>
          Điểm: <strong className="font-bold text-slate-900">{points_total}</strong>
        </p>
        <p>
          Chuỗi hiện tại: {streak.current_weeks} tuần · Tốt nhất: {streak.best_weeks} tuần ·{" "}
          {streak.active ? "Đang duy trì" : "Chưa kích hoạt"}
        </p>
      </div>
    </Card>
  );
}
