import { useMemo, useState } from "react";
import { useCatalog, useSectionItems } from "../api/hooks";
import type { BookNode, SectionItemsOut, SectionNode } from "../api/types";

interface Props {
  /** Reports the selected card ids and how many of them are new (`is_new`). */
  onChange: (cardIds: string[], newCount: number) => void;
}

function newCountOf(ids: string[], isNew: Map<string, boolean>): number {
  return ids.filter((id) => isNew.get(id)).length;
}

export default function CardsetPicker({ onChange }: Props) {
  const catalog = useCatalog();
  const [sectionId, setSectionId] = useState<string | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const items = useSectionItems(sectionId);

  const sections: { book: BookNode; section: SectionNode }[] = useMemo(() => {
    const books = catalog.data?.tracks.flatMap((t) => t.books) ?? [];
    return books.flatMap((b) => b.sections.map((section) => ({ book: b, section })));
  }, [catalog.data]);

  const data: SectionItemsOut | undefined = items.data;
  const isNew = useMemo(() => {
    const m = new Map<string, boolean>();
    data?.items.forEach((it) => it.cards.forEach((c) => m.set(c.card_id, c.is_new)));
    return m;
  }, [data]);

  function pickSection(id: string) {
    setSectionId(id || null);
    setSelected([]);
    onChange([], 0); // switching section clears the selection
  }

  function toggle(cardId: string) {
    const next = selected.includes(cardId)
      ? selected.filter((id) => id !== cardId)
      : [...selected, cardId];
    setSelected(next);
    onChange(next, newCountOf(next, isNew));
  }

  function selectAllNew() {
    const next: string[] = [];
    data?.items.forEach((it) => it.cards.forEach((c) => {
      if (c.is_new) next.push(c.card_id);
    }));
    setSelected(next);
    onChange(next, newCountOf(next, isNew));
  }

  if (catalog.isPending) return <p className="text-gray-500">Đang tải danh mục…</p>;
  if (catalog.isError) {
    return <p role="alert" className="text-red-600">Không tải được danh mục.</p>;
  }

  return (
    <div className="flex flex-col gap-3">
      <label className="flex flex-col gap-1">
        <span className="font-medium">Chọn phần</span>
        <select
          value={sectionId ?? ""}
          onChange={(e) => pickSection(e.target.value)}
          className="rounded border p-2"
        >
          <option value="">— chọn phần —</option>
          {sections.map(({ book, section }) => (
            <option key={section.id} value={section.id}>
              {book.title} · {section.label} — {section.title}
            </option>
          ))}
        </select>
      </label>

      {sectionId && items.isPending && <p className="text-gray-500">Đang tải thẻ…</p>}
      {sectionId && items.isError && (
        <p role="alert" className="text-red-600">Không tải được thẻ của phần này.</p>
      )}
      {sectionId && data && data.items.length === 0 && (
        <p className="rounded bg-gray-50 p-3 text-gray-600">Phần này chưa có thẻ.</p>
      )}

      {data && data.items.length > 0 && (
        <>
          <button
            type="button"
            onClick={selectAllNew}
            className="self-start rounded border px-3 py-1 text-sm focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-600"
          >
            Chọn tất cả thẻ mới
          </button>
          <ul className="flex flex-col gap-3">
            {data.items.map((it) => (
              <li key={it.item_id}>
                <p className="font-medium">{it.term}</p>
                <div className="ml-2 flex flex-col gap-1">
                  {it.cards.map((c) => (
                    <label key={c.card_id} className="flex items-center gap-2">
                      <input
                        type="checkbox"
                        aria-label={`${it.term} · ${c.template}`}
                        checked={selected.includes(c.card_id)}
                        onChange={() => toggle(c.card_id)}
                      />
                      <span>{c.template}</span>
                      {c.is_new && (
                        <span className="rounded bg-green-100 px-1.5 text-xs text-green-800">mới</span>
                      )}
                    </label>
                  ))}
                </div>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
