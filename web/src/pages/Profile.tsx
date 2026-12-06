import { Link } from "react-router-dom";
import { useGoalCurrent, useMe, usePaceMutation } from "../api/hooks";

const PACES = [
  { id: "chill", title: "Chill", desc: "Nhẹ nhàng, đều đặn mỗi ngày", hint: "≈ 5 thẻ mới/ngày" },
  { id: "standard", title: "Standard", desc: "Cân bằng giữa tốc độ và ghi nhớ", hint: "≈ 10 thẻ mới/ngày" },
  { id: "hardcore", title: "Hardcore", desc: "Tăng tốc cho mục tiêu gấp", hint: "≈ 20 thẻ mới/ngày" },
] as const;

export default function Profile() {
  const me = useMe();
  const pace = usePaceMutation();
  const goalCurrent = useGoalCurrent();

  if (me.isPending) return <p className="p-6 text-gray-500">Đang tải…</p>;
  if (me.isError || !me.data) {
    return (
      <main className="mx-auto max-w-md p-6">
        <p role="alert" className="text-red-600">Không tải được hồ sơ.</p>
        <Link to="/" className="mt-3 inline-block text-blue-700 underline">Về trang chủ</Link>
      </main>
    );
  }

  const currentPace = me.data.pace;
  const paceTitle = PACES.find((p) => p.id === currentPace)?.title ?? currentPace;

  return (
    <main className="mx-auto max-w-md p-6">
      <header className="mb-4 flex items-center justify-between">
        <h1 className="text-2xl font-bold">Hồ sơ</h1>
        <Link to="/" className="text-blue-700 underline">Về trang chủ</Link>
      </header>

      <p className="mb-1 text-gray-700">{me.data.email}</p>

      <section className="mb-6" aria-label="Nhịp học">
        <h2 className="mb-2 font-semibold">Nhịp hiện tại: {paceTitle}</h2>
        <div className="flex flex-col gap-3">
          {PACES.map((p) => (
            <button
              key={p.id}
              type="button"
              aria-pressed={p.id === currentPace}
              disabled={pace.isPending}
              onClick={() => pace.mutate(p.id)}
              className={
                "rounded border p-4 text-left focus:outline-none focus:ring-2 focus:ring-blue-600 disabled:opacity-50 " +
                (p.id === currentPace ? "border-blue-600 bg-blue-50" : "hover:bg-blue-50")
              }
            >
              <span className="block font-semibold">{p.title}</span>
              <span className="block text-sm text-gray-600">{p.desc}</span>
              <span className="block text-sm text-blue-700">{p.hint}</span>
            </button>
          ))}
        </div>
        {pace.isError && (
          <p role="alert" className="mt-2 text-red-600">Không đổi được nhịp, vui lòng thử lại.</p>
        )}
      </section>

      <section aria-label="Thống kê">
        <h2 className="mb-2 font-semibold">Thống kê</h2>
        {goalCurrent.isPending ? (
          <p className="text-gray-500">Đang tải thống kê…</p>
        ) : goalCurrent.isError || !goalCurrent.data ? (
          <p role="alert" className="text-red-600">Không tải được thống kê.</p>
        ) : (
          <>
            <p>Điểm: {goalCurrent.data.points_total}</p>
            <p>
              Chuỗi hiện tại: {goalCurrent.data.streak.current_weeks} tuần · Tốt nhất:{" "}
              {goalCurrent.data.streak.best_weeks} tuần ·{" "}
              {goalCurrent.data.streak.active ? "Đang duy trì" : "Chưa kích hoạt"}
            </p>
          </>
        )}
      </section>
    </main>
  );
}
