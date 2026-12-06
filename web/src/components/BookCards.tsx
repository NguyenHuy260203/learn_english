import { Link } from "react-router-dom";
import { useCatalog } from "../api/hooks";
import type { BookNode } from "../api/types";
import { Card } from "./ui/Card";
import { Skeleton } from "./ui/Skeleton";

/** Cover image per track; falls back to a gradient placeholder when missing. */
export function coverForBook(book: BookNode): string {
  return book.track === "sentence" ? "/covers/sentence.jpg" : "/covers/collocation.png";
}

function BookCard({ book }: { book: BookNode }) {
  const total = book.total_cards ?? 0;
  const done = book.done_cards ?? 0;
  const pct = total > 0 ? Math.round((done / total) * 100) : 0;
  return (
    <Link
      to={`/book/${book.slug}`}
      data-testid={`book-card-${book.slug}`}
      className="group block focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-600 focus-visible:ring-offset-2 rounded-2xl"
      aria-label={`${book.title}, hoàn thành ${pct}%`}
    >
      <Card hover className="h-full overflow-hidden">
        <div className="aspect-[3/2] w-full overflow-hidden bg-slate-100">
          <img
            src={coverForBook(book)}
            alt={book.title}
            loading="lazy"
            className="h-full w-full object-cover transition-transform duration-200 group-hover:scale-[1.02]"
          />
        </div>
        <div className="p-4">
          <h3 className="font-bold text-slate-900">{book.title}</h3>
          <p className="mt-1 text-sm text-slate-600">
            {done}/{total} thẻ · {pct}%
          </p>
          <div
            className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-200"
            role="progressbar"
            aria-valuenow={pct}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label={`Tiến độ ${book.title}`}
          >
            <div
              className="h-full rounded-full bg-primary-600 transition-all duration-300"
              style={{ width: `${pct}%` }}
            />
          </div>
        </div>
      </Card>
    </Link>
  );
}

function InboxIcon() {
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
      <path d="M22 12h-6l-2 3h-4l-2-3H2" />
      <path d="M5.45 5.11L2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z" />
    </svg>
  );
}

/** Home book grid: one card per book (by track), cover + overall progress. */
export default function BookCards() {
  const { data, isPending, isError } = useCatalog();

  if (isPending)
    return (
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2" role="status">
        <Skeleton className="h-64 w-full rounded-2xl" />
        <Skeleton className="h-64 w-full rounded-2xl" />
        <p className="sr-only">Đang tải…</p>
      </div>
    );
  if (isError || !data)
    return (
      <Card className="p-5 sm:p-6">
        <p role="alert" className="text-red-600">
          Không tải được danh sách sách.
        </p>
      </Card>
    );

  const books = data.tracks?.flatMap((t) => t.books) ?? [];
  if (!books.length) {
    return (
      <Card className="animate-fade-up border-dashed p-8 text-center">
        <InboxIcon />
        <p className="mt-3 text-slate-600">Chưa có sách nào.</p>
        <Link
          to="/goal"
          className="mt-3 inline-block font-semibold text-primary-700 underline underline-offset-4 hover:text-primary-800"
        >
          Đi đến mục tiêu
        </Link>
      </Card>
    );
  }

  return (
    <nav aria-label="Sách của bạn" className="animate-fade-up">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        {books.map((b) => (
          <BookCard key={b.slug} book={b} />
        ))}
      </div>
      <p className="mt-3">
        <Link
          to="/suspended"
          className="text-sm font-semibold text-primary-700 underline underline-offset-4 hover:text-primary-800"
        >
          Thẻ đã biết
        </Link>
      </p>
    </nav>
  );
}
