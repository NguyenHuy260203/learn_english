import { Link } from "react-router-dom";
import { useGoalCurrent } from "../api/hooks";

export default function GoalCard() {
  const { data, isPending, isError } = useGoalCurrent();

  if (isPending) return <p className="p-4 text-gray-500">Đang tải…</p>;
  if (isError || !data) return <p role="alert" className="text-red-600">Không tải được mục tiêu tuần.</p>;

  const { goal, reminder, points_total, streak } = data;

  return (
    <section className="rounded-lg border p-4" aria-label="Mục tiêu tuần">
      <h3 className="mb-2 font-bold">Mục tiêu tuần</h3>
      {goal ? (
        <div className="mb-2">
          <p>
            Thẻ mới tuần này: <strong>{goal.achieved_new_cards}/{goal.target_new_cards}</strong>
          </p>
          <progress
            className="w-full"
            max={goal.target_new_cards || 1}
            value={goal.achieved_new_cards}
            aria-label="Tiến độ thẻ mới"
          />
          <Link to="/goal" className="text-sm text-blue-700 underline">Sửa mục tiêu</Link>
        </div>
      ) : (
        reminder && (
          <p className="mb-2 rounded bg-yellow-50 p-2 text-yellow-800">
            Bạn chưa đặt mục tiêu tuần này.{" "}
            <Link to="/goal" className="font-medium underline">Đặt mục tiêu tuần</Link> để giữ nhịp học.
          </p>
        )
      )}
      <p>Điểm: {points_total}</p>
      <p>
        Chuỗi hiện tại: {streak.current_weeks} tuần · Tốt nhất: {streak.best_weeks} tuần ·{" "}
        {streak.active ? "Đang duy trì" : "Chưa kích hoạt"}
      </p>
    </section>
  );
}
