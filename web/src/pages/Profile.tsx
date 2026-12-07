import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useGoalCurrent, useMe, usePaceMutation, useResetProgress } from "../api/hooks";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Input } from "../components/ui/Input";

const PACES = [
  { id: "chill", title: "Chill", desc: "Nhẹ nhàng, đều đặn mỗi ngày", hint: "≈ 5 thẻ mới/ngày" },
  { id: "standard", title: "Standard", desc: "Cân bằng giữa tốc độ và ghi nhớ", hint: "≈ 10 thẻ mới/ngày" },
  { id: "hardcore", title: "Hardcore", desc: "Tăng tốc cho mục tiêu gấp", hint: "≈ 20 thẻ mới/ngày" },
] as const;

const linkClasses =
  "font-medium text-primary-700 underline decoration-primary-300 underline-offset-2 transition-colors duration-200 hover:text-primary-800";

export default function Profile() {
  const me = useMe();
  const pace = usePaceMutation();
  const goalCurrent = useGoalCurrent();
  const reset = useResetProgress();
  const navigate = useNavigate();

  const [confirmOpen, setConfirmOpen] = useState(false);
  const [confirmText, setConfirmText] = useState("");
  const resetTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    return () => {
      if (resetTimer.current !== null) clearTimeout(resetTimer.current);
    };
  }, []);

  const onResetSuccess = () => {
    // Navigate back home once the success message has been readable for a beat;
    // the hook already cleared the query cache so Home refetches counts = 0.
    resetTimer.current = setTimeout(() => navigate("/"), 1500);
  };

  if (me.isPending) return <p className="p-6 text-slate-500">Đang tải…</p>;
  if (me.isError || !me.data) {
    return (
      <main className="mx-auto max-w-md p-6">
        <p role="alert" className="text-red-600">Không tải được hồ sơ.</p>
        <Link to="/" className={`mt-3 inline-block ${linkClasses}`}>Về trang chủ</Link>
      </main>
    );
  }

  const currentPace = me.data.pace;
  const paceTitle = PACES.find((p) => p.id === currentPace)?.title ?? currentPace;

  return (
    <main className="mx-auto max-w-md p-6">
      <div className="animate-fade-up">
        <header className="mb-4 flex items-center justify-between">
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Hồ sơ</h1>
          <Link to="/" className={linkClasses}>Về trang chủ</Link>
        </header>

        <p className="mb-1 text-slate-600">{me.data.email}</p>

        <section className="mb-6" aria-label="Nhịp học">
          <h2 className="mb-2 font-semibold text-slate-900">Nhịp hiện tại: {paceTitle}</h2>
          <div className="flex flex-col gap-3">
            {PACES.map((p) => {
              const selected = p.id === currentPace;
              return (
                <button
                  key={p.id}
                  type="button"
                  aria-pressed={selected}
                  disabled={pace.isPending}
                  onClick={() => pace.mutate(p.id)}
                  className={`rounded-xl border p-4 text-left transition-colors duration-200 focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-600 focus-visible:ring-offset-2 disabled:opacity-50 ${
                    selected
                      ? "border-primary-600 bg-primary-50 ring-1 ring-primary-600"
                      : "border-slate-200 bg-white hover:border-primary-200 hover:bg-primary-50/50"
                  }`}
                >
                  <span className="block font-semibold text-slate-900">{p.title}</span>
                  <span className="block text-sm text-slate-600">{p.desc}</span>
                  <span className="mt-1 block text-sm font-medium text-primary-700">{p.hint}</span>
                </button>
              );
            })}
          </div>
          {pace.isError && (
            <p role="alert" className="mt-2 text-red-600">Không đổi được nhịp, vui lòng thử lại.</p>
          )}
        </section>

        <section aria-label="Thống kê">
          <h2 className="mb-2 font-semibold text-slate-900">Thống kê</h2>
          {goalCurrent.isPending ? (
            <p className="text-slate-500">Đang tải thống kê…</p>
          ) : goalCurrent.isError || !goalCurrent.data ? (
            <p role="alert" className="text-red-600">Không tải được thống kê.</p>
          ) : (
            <Card className="p-4">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <p className="text-sm text-slate-500">Điểm</p>
                  <p className="text-2xl font-bold text-primary-700">{goalCurrent.data.points_total}</p>
                </div>
                <div>
                  <p className="text-sm text-slate-500">Chuỗi</p>
                  <p className="text-2xl font-bold text-primary-700">
                    {goalCurrent.data.streak.current_weeks} tuần
                  </p>
                  <p className="mt-0.5 text-xs text-slate-600">
                    Chuỗi hiện tại: {goalCurrent.data.streak.current_weeks} tuần · Tốt nhất:{" "}
                    {goalCurrent.data.streak.best_weeks} tuần ·{" "}
                    {goalCurrent.data.streak.active ? "Đang duy trì" : "Chưa kích hoạt"}
                  </p>
                </div>
              </div>
            </Card>
          )}
        </section>

        <section aria-label="Vùng nguy hiểm" className="mt-6">
          <h2 className="mb-2 font-semibold text-slate-900">Vùng nguy hiểm</h2>
          <Card className="border-red-200 p-4">
            <p className="text-sm text-slate-600">
              Xoá toàn bộ lịch sử học (mọi thẻ, mọi sách): điểm, chuỗi, thẻ đã biết.
              Không thể hoàn tác.
            </p>
            {!confirmOpen ? (
              <Button
                variant="danger"
                className="mt-3"
                onClick={() => {
                  setConfirmText("");
                  reset.reset();
                  setConfirmOpen(true);
                }}
              >
                Đặt lại tiến độ học
              </Button>
            ) : (
              <div data-testid="reset-confirm-panel" className="mt-3">
                <Input
                  aria-label="Gõ Confirm để xác nhận"
                  placeholder="Gõ Confirm để xác nhận"
                  value={confirmText}
                  onChange={(e) => setConfirmText(e.target.value)}
                  disabled={reset.isPending}
                />
                <p className="mt-2 text-xs font-medium text-red-700">
                  Thao tác này xoá vĩnh viễn toàn bộ tiến độ học và không thể hoàn tác.
                </p>
                <div className="mt-3 flex gap-2">
                  <Button
                    variant="danger"
                    disabled={confirmText !== "Confirm" || reset.isPending}
                    onClick={() => reset.mutate(undefined, { onSuccess: onResetSuccess })}
                  >
                    {reset.isPending ? "Đang xoá…" : "Xoá toàn bộ lịch sử học"}
                  </Button>
                  <Button
                    variant="secondary"
                    disabled={reset.isPending}
                    onClick={() => {
                      setConfirmOpen(false);
                      setConfirmText("");
                      reset.reset();
                    }}
                  >
                    Huỷ
                  </Button>
                </div>
                {reset.isSuccess && (
                  <p className="mt-2 text-sm font-medium text-emerald-700">
                    Đã đặt lại tiến độ học. Đang về trang chủ…
                  </p>
                )}
                {reset.isError && (
                  <p role="alert" className="mt-2 text-sm text-red-600">
                    Không reset được, vui lòng thử lại.
                  </p>
                )}
              </div>
            )}
          </Card>
        </section>
      </div>
    </main>
  );
}
