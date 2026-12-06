import { useEffect } from "react";

export type Rating = 1 | 2 | 3 | 4;

const BUTTONS: { rating: Rating; label: string; cls: string }[] = [
  { rating: 1, label: "Again", cls: "bg-red-100 text-red-800 hover:bg-red-200" },
  { rating: 2, label: "Hard", cls: "bg-accent-100 text-accent-800 hover:bg-accent-200" },
  { rating: 3, label: "Good", cls: "bg-green-100 text-green-800 hover:bg-green-200" },
  { rating: 4, label: "Easy", cls: "bg-blue-100 text-blue-800 hover:bg-blue-200" },
];

export function GradeBar({ onGrade }: { onGrade: (rating: Rating) => void }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.repeat) return;
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const t = e.target as HTMLElement | null;
      if (t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.isContentEditable)) return;
      if (e.key === "1" || e.key === "2" || e.key === "3" || e.key === "4") {
        onGrade(Number(e.key) as Rating);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onGrade]);

  return (
    <div role="group" aria-label="Chấm điểm" className="mt-4 grid grid-cols-4 gap-2">
      {BUTTONS.map((b) => (
        <button
          key={b.rating}
          type="button"
          onClick={() => onGrade(b.rating)}
          className={`rounded-xl px-3 py-2.5 text-sm font-semibold transition-all duration-200 active:scale-[0.98] focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-600 focus-visible:ring-offset-2 ${b.cls}`}
        >
          {b.label} <kbd className="ml-1 rounded bg-white/60 px-1 text-xs font-semibold">{b.rating}</kbd>
        </button>
      ))}
    </div>
  );
}
