import { Link, useParams } from "react-router-dom";
import { useCatalog } from "../api/hooks";
import type { BookNode, SectionNode } from "../api/types";
import { Badge } from "../components/ui/Badge";
import { Card } from "../components/ui/Card";
import { Skeleton } from "../components/ui/Skeleton";
import { coverForBook } from "../components/BookCards";

const linkClasses =
  "font-medium text-primary-700 underline decoration-primary-300 underline-offset-2 transition-colors duration-200 hover:text-primary-800";

/** Study-part groups, in fixed display order. */
const GROUP_ORDER = ["collocation", "sentence"] as const;

const GROUP_HEADING: Record<string, string> = {
  collocation: "Học theo collocation",
  sentence: "Học theo câu",
};

interface UnitRowProps {
  book: BookNode;
  section: SectionNode;
  /** When set, progress + link scope to this study-part group. */
  group?: string;
}

function UnitRow({ book, section, group }: UnitRowProps) {
  const name = [section.label, section.title].filter((s) => s && s.trim()).join(" — ");
  const counts = group ? section.groups?.[group] : undefined;
  const total = (counts?.total_cards ?? section.total_cards) ?? 0;
  const done = (counts?.done_cards ?? section.done_cards) ?? 0;
  const completed = total > 0 && done >= total;
  const pct = total > 0 ? Math.round((done / total) * 100) : 0;
  const groupParam = group ? `&group=${encodeURIComponent(group)}` : "";
  const href = `/review?book=${encodeURIComponent(book.slug)}&section=${encodeURIComponent(section.id)}${groupParam}`;
  return (
    <li>
      <Link
        to={href}
        className="group block rounded-xl border border-slate-200 bg-white p-4 transition-colors duration-150 hover:border-primary-200 hover:bg-primary-50/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-600"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-semibold text-slate-900 group-hover:text-primary-800">{name}</span>
          <span className="flex items-center gap-2">
            <span className="text-sm tabular-nums text-slate-600">
              {done}/{total}
            </span>
            {completed && <Badge tone="teal">Hoàn thành</Badge>}
          </span>
        </div>
        <div
          className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-200"
          role="progressbar"
          aria-valuenow={pct}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label={`Tiến độ ${name}`}
        >
          <div
            className="h-full rounded-full bg-primary-600 transition-all duration-300"
            style={{ width: `${pct}%` }}
          />
        </div>
      </Link>
    </li>
  );
}

export default function BookPage() {
  const { slug } = useParams<{ slug: string }>();
  const { data, isPending, isError } = useCatalog();

  if (isPending)
    return (
      <main className="mx-auto max-w-3xl animate-fade-up p-6" role="status">
        <Skeleton className="h-40 w-full rounded-2xl" />
        <Skeleton className="mt-4 h-10 w-full rounded-xl" />
        <Skeleton className="mt-2 h-10 w-full rounded-xl" />
        <p className="sr-only">Đang tải…</p>
      </main>
    );
  if (isError || !data)
    return (
      <main className="mx-auto max-w-3xl p-6">
        <p role="alert" className="text-red-600">
          Không tải được danh sách sách.
        </p>
        <Link to="/" className={`mt-3 inline-block ${linkClasses}`}>
          Về trang chủ
        </Link>
      </main>
    );

  const book = data.tracks?.flatMap((t) => t.books).find((b) => b.slug === slug);
  if (!book)
    return (
      <main className="mx-auto max-w-3xl p-6">
        <Card className="animate-fade-up border-dashed p-8 text-center">
          <p className="text-slate-600">Không tìm thấy sách này.</p>
          <Link to="/" className={`mt-3 inline-block ${linkClasses}`}>
            Về trang chủ
          </Link>
        </Card>
      </main>
    );

  const total = book.total_cards ?? 0;
  const done = book.done_cards ?? 0;
  const pct = total > 0 ? Math.round((done / total) * 100) : 0;
  const group = book.grouping_label?.trim();
  const sections = book.sections ?? [];
  const groupKeys = GROUP_ORDER.filter((g) =>
    sections.some((s) => (s.groups?.[g]?.total_cards ?? 0) > 0),
  );
  const splitByGroup = groupKeys.length >= 2;

  return (
    <main className="mx-auto max-w-3xl animate-fade-up p-6">
      <header className="mb-6 flex items-center justify-between">
        <Link to="/" className={linkClasses}>
          Về trang chủ
        </Link>
      </header>

      <Card className="mb-6 overflow-hidden">
        <div className="flex flex-col sm:flex-row">
          <div className="aspect-[3/2] w-full shrink-0 overflow-hidden bg-slate-100 sm:aspect-auto sm:w-48">
            <img
              src={coverForBook(book)}
              alt={book.title}
              loading="lazy"
              className="h-full w-full object-cover"
            />
          </div>
          <div className="flex min-w-0 flex-1 flex-col justify-center p-5">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">{book.title}</h1>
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
        </div>
      </Card>

      {total === 0 ? (
        <Card className="border-dashed p-8 text-center">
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
            <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" />
            <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" />
          </svg>
          <p className="mt-3 text-slate-600">Chưa có thẻ nào trong sách này.</p>
          <Link to="/" className={`mt-3 inline-block ${linkClasses}`}>
            Về trang chủ
          </Link>
        </Card>
      ) : splitByGroup ? (
        groupKeys.map((g) => (
          <section key={g} aria-label={`Danh sách ${GROUP_HEADING[g].toLowerCase()}`} className="mb-6">
            <h2 className="mb-3 text-lg font-bold text-slate-900">{GROUP_HEADING[g]}</h2>
            <ul className="flex flex-col gap-3">
              {sections
                .filter((s) => (s.groups?.[g]?.total_cards ?? 0) > 0)
                .map((s) => (
                  <UnitRow key={s.id} book={book} section={s} group={g} />
                ))}
            </ul>
          </section>
        ))
      ) : (
        <section aria-label={group ? `Danh sách ${group.toLowerCase()}` : "Danh sách phần"}>
          <h2 className="mb-3 text-lg font-bold text-slate-900">
            {group ? `Chọn ${group.toLowerCase()}` : "Chọn phần"}
          </h2>
          <ul className="flex flex-col gap-3">
            {sections.map((s) => (
              <UnitRow key={s.id} book={book} section={s} />
            ))}
          </ul>
        </section>
      )}
    </main>
  );
}
