import { Link } from "react-router-dom";
import { useSuspendedList, useUnsuspend } from "../api/hooks";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Skeleton } from "../components/ui/Skeleton";

const linkClasses =
  "font-medium text-primary-700 underline decoration-primary-300 underline-offset-2 transition-colors duration-200 hover:text-primary-800";

function BookmarkIcon() {
  return (
    <svg
      className="mx-auto h-10 w-10 text-slate-400"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z" />
    </svg>
  );
}

export default function Suspended() {
  const { data, isPending, isError } = useSuspendedList();
  const unsuspend = useUnsuspend();

  if (isPending)
    return (
      <main className="mx-auto max-w-3xl animate-fade-up p-6" role="status">
        <Skeleton className="h-16 w-full rounded-xl" />
        <Skeleton className="mt-3 h-16 w-full rounded-xl" />
        <p className="sr-only">Đang tải…</p>
      </main>
    );
  if (isError || !data)
    return (
      <main className="mx-auto max-w-3xl p-6">
        <p role="alert" className="text-red-600">
          Không tải được danh sách thẻ đã biết.
        </p>
        <Link to="/" className={`mt-3 inline-block ${linkClasses}`}>
          Về trang chủ
        </Link>
      </main>
    );

  return (
    <main className="mx-auto max-w-3xl animate-fade-up p-6">
      <header className="mb-6 flex items-center justify-between">
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Thẻ đã biết</h1>
        <Link to="/" className={linkClasses}>
          Về trang chủ
        </Link>
      </header>

      <p className="mb-4 text-sm text-slate-600">
        Những thẻ bạn đánh dấu "Biết rồi" sẽ không còn xuất hiện trong buổi ôn. Bấm "Học lại" để
        đưa thẻ trở lại deck.
      </p>

      {data.items.length === 0 ? (
        <Card className="border-dashed p-8 text-center">
          <BookmarkIcon />
          <p className="mt-3 text-slate-600">Chưa có thẻ nào được đánh dấu "Biết rồi".</p>
          <Link to="/" className={`mt-3 inline-block ${linkClasses}`}>
            Về trang chủ
          </Link>
        </Card>
      ) : (
        <ul className="flex flex-col gap-3">
          {data.items.map((it) => (
            <li key={it.card_id}>
              <Card className="flex flex-wrap items-center justify-between gap-3 p-4">
                <div className="min-w-0">
                  <p className="font-semibold text-slate-900">{it.term}</p>
                  <p className="mt-0.5 text-sm text-slate-600">
                    {it.book_title} · {it.section_label}
                  </p>
                </div>
                <span className="flex items-center gap-2">
                  <Badge tone="gray">{it.template}</Badge>
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={unsuspend.isPending}
                    onClick={() => unsuspend.mutate({ card_id: it.card_id })}
                  >
                    Học lại
                  </Button>
                </span>
              </Card>
            </li>
          ))}
        </ul>
      )}

      {unsuspend.isError && (
        <p role="alert" className="mt-3 text-red-600">
          Không khôi phục được thẻ, vui lòng thử lại.
        </p>
      )}
    </main>
  );
}
