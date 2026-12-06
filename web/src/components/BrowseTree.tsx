import { Link } from "react-router-dom";
import { useCatalog } from "../api/hooks";
import type { BookNode, SectionNode } from "../api/types";
import { Badge } from "./ui/Badge";
import { Card } from "./ui/Card";
import { Skeleton } from "./ui/Skeleton";

function CountBadge({ kind, value }: { kind: "đến hạn" | "mới"; value: number }) {
  const n = Number.isFinite(value) ? value : 0;
  return (
    <Badge tone={kind === "đến hạn" ? "amber" : "green"}>
      <span className="sr-only">{kind}</span>{" "}
      {n}
    </Badge>
  );
}

function ChevronRight() {
  return (
    <svg
      className="h-4 w-4 shrink-0 text-slate-400 transition-transform duration-200 group-hover:translate-x-0.5 group-hover:text-primary-700"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M9 18l6-6-6-6" />
    </svg>
  );
}

function SectionRow({ book, section }: { book: BookNode; section: SectionNode }) {
  const name = [section.label, section.title].filter((s) => s && s.trim()).join(" — ");
  const href = `/review?book=${encodeURIComponent(book.slug)}&section=${encodeURIComponent(section.id)}`;
  return (
    <li>
      <Link
        to={href}
        className="group flex items-center justify-between gap-3 rounded-lg px-3 py-2 transition-colors duration-150 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-600"
      >
        <span className="text-slate-700 group-hover:text-slate-900">{name}</span>
        <span className="flex shrink-0 items-center gap-2">
          <CountBadge kind="đến hạn" value={section.due_count} />
          <CountBadge kind="mới" value={section.new_count} />
          <ChevronRight />
        </span>
      </Link>
    </li>
  );
}

function Book({ book }: { book: BookNode }) {
  const group = book.grouping_label?.trim();
  return (
    <div className="mb-4 last:mb-0">
      <h4 className="font-bold text-slate-900">{book.title}</h4>
      <p className="mb-2 text-sm text-slate-500">
        {group ? `Chọn ${group.toLowerCase()} để ôn` : "Chọn phần để ôn"}
      </p>
      <ul className="space-y-1">
        {book.sections.map((s) => (
          <SectionRow key={s.id} book={book} section={s} />
        ))}
      </ul>
    </div>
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

export default function BrowseTree() {
  const { data, isPending, isError } = useCatalog();

  if (isPending)
    return (
      <Card role="status" className="p-5 sm:p-6">
        <Skeleton className="h-4 w-40" />
        <Skeleton className="mt-3 h-10 w-full" />
        <p className="sr-only">Đang tải…</p>
      </Card>
    );
  if (isError || !data)
    return (
      <Card className="p-5 sm:p-6">
        <p role="alert" className="text-red-600">
          Không tải được danh sách sách.
        </p>
      </Card>
    );
  if (!data.tracks?.length) {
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
    <nav aria-label="Duyệt sách" className="animate-fade-up">
      {data.tracks.map((t) => (
        <section key={t.track} className="mb-6 last:mb-0">
          <h3 className="mb-3 text-lg font-bold capitalize text-slate-900">{t.track}</h3>
          {t.books.map((b) => (
            <Book key={b.slug} book={b} />
          ))}
        </section>
      ))}
    </nav>
  );
}
