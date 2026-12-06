import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { usePaceMutation } from "../api/hooks";
import { Card } from "../components/ui/Card";

const PACES = [
  { id: "chill", title: "Chill", desc: "Nhẹ nhàng, đều đặn mỗi ngày", hint: "≈ 5 thẻ mới/ngày" },
  { id: "standard", title: "Standard", desc: "Cân bằng giữa tốc độ và ghi nhớ", hint: "≈ 10 thẻ mới/ngày" },
  { id: "hardcore", title: "Hardcore", desc: "Tăng tốc cho mục tiêu gấp", hint: "≈ 20 thẻ mới/ngày" },
] as const;

export default function Onboarding() {
  const navigate = useNavigate();
  const pace = usePaceMutation();
  const [picked, setPicked] = useState<string | null>(null);

  return (
    <main className="mx-auto max-w-md p-4">
      <Card className="mt-16 p-8">
        <div className="animate-fade-up">
          <h1 className="mb-1 text-3xl font-bold tracking-tight text-slate-900">Chọn nhịp học</h1>
          <p className="mb-6 text-slate-600">Bạn có thể đổi lại sau.</p>
          <div className="flex flex-col gap-3">
            {PACES.map((p) => {
              const selected = picked === p.id;
              return (
                <button
                  key={p.id}
                  type="button"
                  aria-pressed={selected}
                  disabled={pace.isPending}
                  onClick={() => {
                    setPicked(p.id);
                    pace.mutate(p.id, { onSuccess: () => navigate("/") });
                  }}
                  className={`rounded-xl border p-4 text-left transition-colors duration-200 focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-600 focus-visible:ring-offset-2 disabled:opacity-50 ${
                    selected
                      ? "border-primary-600 bg-primary-50 ring-1 ring-primary-600"
                      : "border-slate-200 bg-white hover:border-primary-200"
                  }`}
                >
                  <span className="flex items-center justify-between">
                    <span className="font-semibold text-slate-900">{p.title}</span>
                    {selected && (
                      <svg
                        aria-hidden="true"
                        className="h-5 w-5 text-primary-600"
                        viewBox="0 0 20 20"
                        fill="currentColor"
                      >
                        <path
                          fillRule="evenodd"
                          d="M16.704 5.29a1 1 0 0 1 .006 1.414l-7.2 7.3a1 1 0 0 1-1.42.005l-3.8-3.8a1 1 0 1 1 1.414-1.415l3.096 3.096 6.49-6.594a1 1 0 0 1 1.414-.006Z"
                          clipRule="evenodd"
                        />
                      </svg>
                    )}
                  </span>
                  <span className="mt-0.5 block text-sm text-slate-600">{p.desc}</span>
                  <span className="mt-1 block text-sm font-medium text-primary-700">{p.hint}</span>
                </button>
              );
            })}
          </div>
          {pace.isError && (
            <p role="alert" className="mt-3 text-sm text-red-600">
              Đã xảy ra lỗi, vui lòng thử lại
            </p>
          )}
        </div>
      </Card>
    </main>
  );
}
