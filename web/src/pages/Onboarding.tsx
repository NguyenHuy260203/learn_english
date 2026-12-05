import { useNavigate } from "react-router-dom";
import { usePaceMutation } from "../api/hooks";

const PACES = [
  { id: "chill", title: "Chill", desc: "Nhẹ nhàng, đều đặn mỗi ngày", hint: "≈ 5 thẻ mới/ngày" },
  { id: "standard", title: "Standard", desc: "Cân bằng giữa tốc độ và ghi nhớ", hint: "≈ 10 thẻ mới/ngày" },
  { id: "hardcore", title: "Hardcore", desc: "Tăng tốc cho mục tiêu gấp", hint: "≈ 20 thẻ mới/ngày" },
] as const;

export default function Onboarding() {
  const navigate = useNavigate();
  const pace = usePaceMutation();

  return (
    <main className="mx-auto max-w-md p-6">
      <h1 className="mb-1 text-2xl font-bold">Chọn nhịp học</h1>
      <p className="mb-4 text-gray-600">Bạn có thể đổi lại sau.</p>
      <div className="flex flex-col gap-3">
        {PACES.map((p) => (
          <button
            key={p.id}
            type="button"
            disabled={pace.isPending}
            onClick={() => pace.mutate(p.id, { onSuccess: () => navigate("/") })}
            className="rounded border p-4 text-left hover:bg-blue-50 focus:outline-none focus:ring-2 focus:ring-blue-600 disabled:opacity-50"
          >
            <span className="block font-semibold">{p.title}</span>
            <span className="block text-sm text-gray-600">{p.desc}</span>
            <span className="block text-sm text-blue-700">{p.hint}</span>
          </button>
        ))}
      </div>
      {pace.isError && (
        <p role="alert" className="mt-3 text-red-600">
          Đã xảy ra lỗi, vui lòng thử lại
        </p>
      )}
    </main>
  );
}
