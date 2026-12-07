import { useMemo, useState } from "react";
import { useCatalog, useSectionItems } from "../api/hooks";
import type { BookNode, SectionItemsOut, SectionNode } from "../api/types";
import { Button } from "./ui/Button";
import { Badge } from "./ui/Badge";
import { sectionDisplayName } from "./sectionName";

interface Props {
  /** Reports the selected card ids and how many of them are new (`is_new`). */
  onChange: (cardIds: string[], newCount: number) => void;
}

function newCountOf(ids: string[], isNew: Map<string, boolean>): number {
  return ids.filter((id) => isNew.get(id)).length;
}

const selectClasses =
  "h-11 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 transition-colors duration-200 focus:border-primary-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-600 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50";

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

  if (catalog.isPending) return <p className="text-slate-500">Đang tải danh mục…</p>;
  if (catalog.isError) {
    return <p role="alert" className="text-red-600">Không tải được danh mục.</p>;
  }

  return (
    <div className="flex flex-col gap-3">
      <label className="flex flex-col gap-1">
        <span className="font-medium text-slate-900">Chọn phần</span>
        <select
          value={sectionId ?? ""}
          onChange={(e) => pickSection(e.target.value)}
          className={selectClasses}
        >
          <option value="">— chọn phần —</option>
          {sections.map(({ book, section }) => (
            <option key={section.id} value={section.id}>
              {book.title} · {sectionDisplayName(section)}
            </option>
          ))}
        </select>
      </label>

      {sectionId && items.isPending && <p className="text-slate-500">Đang tải thẻ…</p>}
      {sectionId && items.isError && (
        <p role="alert" className="text-red-600">Không tải được thẻ của phần này.</p>
      )}
      {sectionId && data && data.items.length === 0 && (
        <p className="rounded-xl bg-slate-50 p-3 text-slate-600">Phần này chưa có thẻ.</p>
      )}

      {data && data.items.length > 0 && (
        <>
          <Button variant="secondary" size="sm" className="self-start" onClick={selectAllNew}>
            Chọn tất cả thẻ mới
          </Button>
          <ul className="flex flex-col gap-3">
            {data.items.map((it) => (
              <li
                key={it.item_id}
                className="rounded-xl border border-slate-200 bg-white p-3 transition-colors duration-200 hover:border-primary-200 hover:bg-primary-50/40"
              >
                <p className="font-medium text-slate-900">{it.term}</p>
                <div className="ml-2 mt-1 flex flex-col gap-1.5">
                  {it.cards.map((c) => (
                    <label key={c.card_id} className="flex cursor-pointer items-center gap-2">
                      <input
                        type="checkbox"
                        aria-label={`${it.term} · ${c.template}`}
                        checked={selected.includes(c.card_id)}
                        onChange={() => toggle(c.card_id)}
                        className="h-[18px] w-[18px] rounded border-slate-300 accent-primary-600"
                      />
                      <span className="text-sm text-slate-700">{c.template}</span>
                      {c.is_new && <Badge tone="green">mới</Badge>}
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
