import { Link } from "react-router-dom";
import { useCatalog } from "../api/hooks";
import type { BookNode, SectionNode } from "../api/types";

const focus = "focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-600";

function Badge({ kind, value }: { kind: "đến hạn" | "mới"; value: number }) {
  const n = Number.isFinite(value) ? value : 0;
  const color = kind === "đến hạn" ? "bg-amber-100 text-amber-800" : "bg-green-100 text-green-800";
  return (
    <span className={`rounded px-2 py-0.5 text-xs font-medium ${color}`}>
      <span className="sr-only">{kind}</span>
      {" "}
      {n}
    </span>
  );
}

function SectionRow({ book, section }: { book: BookNode; section: SectionNode }) {
  const name = [section.label, section.title].filter((s) => s && s.trim()).join(" — ");
  const href = `/review?book=${encodeURIComponent(book.slug)}&section=${encodeURIComponent(section.id)}`;
  return (
    <li>
      <Link to={href} className={`flex items-center justify-between rounded px-3 py-2 hover:bg-gray-50 ${focus}`}>
        <span>{name}</span>
        <span className="flex gap-2">
          <Badge kind="đến hạn" value={section.due_count} />
          <Badge kind="mới" value={section.new_count} />
        </span>
      </Link>
    </li>
  );
}

function Book({ book }: { book: BookNode }) {
  const group = book.grouping_label?.trim();
  return (
    <div className="mb-4">
      <h4 className="font-semibold">{book.title}</h4>
      <p className="mb-1 text-sm text-gray-500">{group ? `Chọn ${group.toLowerCase()} để ôn` : "Chọn phần để ôn"}</p>
      <ul>
        {book.sections.map((s) => (
          <SectionRow key={s.id} book={book} section={s} />
        ))}
      </ul>
    </div>
  );
}

export default function BrowseTree() {
  const { data, isPending, isError } = useCatalog();

  if (isPending) return <p className="p-4 text-gray-500">Đang tải…</p>;
  if (isError || !data) return <p role="alert" className="text-red-600">Không tải được danh sách sách.</p>;
  if (!data.tracks?.length) {
    return <p className="rounded border border-dashed p-4 text-gray-600">Chưa có sách nào.</p>;
  }

  return (
    <nav aria-label="Duyệt sách">
      {data.tracks.map((t) => (
        <section key={t.track} className="mb-6">
          <h3 className="mb-2 text-lg font-bold capitalize">{t.track}</h3>
          {t.books.map((b) => (
            <Book key={b.slug} book={b} />
          ))}
        </section>
      ))}
    </nav>
  );
}
