import { useEffect, useRef } from "react";
import { useLookup } from "../api/hooks";
import { playAudio } from "./audio";

/** Collect displayable strings from an unknown definitions shape (string[] / object[] / nested). */
export function extractDefinitions(value: unknown, depth = 0, out: string[] = []): string[] {
  if (out.length >= 8 || depth > 4 || value == null) return out;
  if (typeof value === "string") {
    if (value.trim()) out.push(value.trim());
  } else if (Array.isArray(value)) {
    for (const v of value) extractDefinitions(v, depth + 1, out);
  } else if (typeof value === "object") {
    for (const v of Object.values(value as Record<string, unknown>)) extractDefinitions(v, depth + 1, out);
  }
  return out;
}

export function WordPopover({ word, onClose }: { word: string; onClose: () => void }) {
  const { data, isLoading, isError } = useLookup(word);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    const onDown = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) onClose();
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onDown);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onDown);
    };
  }, [onClose]);

  const entry = data?.found ? data.entry : null;
  const defs = entry ? extractDefinitions(entry.definitions) : [];
  const fallback = data?.fallback_url ?? `https://www.oxfordlearnersdictionaries.com/definition/english/${encodeURIComponent(word)}`;

  return (
    <div
      ref={ref}
      role="dialog"
      aria-label={`Tra từ ${word}`}
      className="absolute left-0 top-full z-20 mt-1 w-64 rounded-lg border border-slate-200 bg-white p-3 text-left text-sm font-normal text-slate-800 shadow-lg"
    >
      {isLoading ? (
        <span role="status" aria-label="Đang tra">…</span>
      ) : entry ? (
        <div className="space-y-2">
          <div className="flex items-baseline gap-2">
            <span className="font-semibold">{entry.word}</span>
            {entry.pos && <span className="italic text-slate-500">{entry.pos}</span>}
          </div>
          {(entry.ipa_uk || entry.ipa_us) && (
            <div className="text-slate-600">
              {entry.ipa_uk && <span className="mr-2">UK {entry.ipa_uk}</span>}
              {entry.ipa_us && <span>US {entry.ipa_us}</span>}
            </div>
          )}
          {defs.length > 0 && (
            <ul className="list-disc space-y-1 pl-4">
              {defs.map((d, i) => (
                <li key={i}>{d}</li>
              ))}
            </ul>
          )}
          <div className="flex gap-2">
            {entry.audio_uk && (
              <button type="button" className="rounded border px-2 py-0.5" onClick={() => playAudio(entry.audio_uk!)}>
                UK ▶
              </button>
            )}
            {entry.audio_us && (
              <button type="button" className="rounded border px-2 py-0.5" onClick={() => playAudio(entry.audio_us!)}>
                US ▶
              </button>
            )}
          </div>
        </div>
      ) : (
        <div className="space-y-1">
          {isError && <p className="text-slate-500">Không tra được từ này.</p>}
          <a href={fallback} target="_blank" rel="noopener" className="text-blue-600 underline">
            Tra trên Oxford
          </a>
        </div>
      )}
    </div>
  );
}
