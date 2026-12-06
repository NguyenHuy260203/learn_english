import { useCallback, useState } from "react";
import { WordPopover } from "./WordPopover";

// A word: letters/numbers/marks, with inner apostrophes/hyphens. Edge punctuation is never part of a match.
const WORD_RE = /[\p{L}\p{N}\p{M}]+(?:['’-][\p{L}\p{N}\p{M}]+)*/gu;

type Part = { text: string; word: boolean };

function split(text: string): Part[] {
  const parts: Part[] = [];
  let last = 0;
  for (const m of text.matchAll(WORD_RE)) {
    const i = m.index ?? 0;
    if (i > last) parts.push({ text: text.slice(last, i), word: false });
    parts.push({ text: m[0], word: true });
    last = i + m[0].length;
  }
  if (last < text.length) parts.push({ text: text.slice(last), word: false });
  return parts;
}

export function ClickableText({
  text,
  className,
  interactive = true,
}: {
  text: string;
  className?: string;
  /** When false, render plain text — no lookup buttons, no popover, no hover background. */
  interactive?: boolean;
}) {
  const [open, setOpen] = useState<number | null>(null); // index of the part with the open popover
  const close = useCallback(() => setOpen(null), []);

  if (!interactive) return <span className={className}>{text}</span>;

  return (
    <span className={className}>
      {split(text).map((p, i) =>
        !p.word ? (
          <span key={i}>{p.text}</span>
        ) : (
          <span key={i} className="relative inline-block">
            <button
              type="button"
              className="cursor-pointer rounded-sm transition-colors duration-150 hover:bg-primary-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-600 focus-visible:ring-offset-1"
              onClick={() => setOpen(open === i ? null : i)}
            >
              {p.text}
            </button>
            {open === i && <WordPopover word={p.text} onClose={close} />}
          </span>
        ),
      )}
    </span>
  );
}
