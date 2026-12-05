import { useState, type ReactNode } from "react";
import { ClickableText } from "../../dictionary/ClickableText";
import { isAcceptable } from "../tolerance";
import { GradeBar, type Rating } from "../GradeBar";

/** Shared type-then-reveal shell for cloze / en_vi / vi_en. Hint never gates the GradeBar. */
export function TypedCard({
  expected,
  label,
  front,
  blankInput,
  revealed: revealedView,
  onGrade,
}: {
  expected: string;
  label: string;
  /** Rendered above the input (null when the blank is inline). */
  front: ReactNode;
  /** Optional renderer for an inline blank; receives the input element. */
  blankInput?: (input: ReactNode) => ReactNode;
  revealed: ReactNode;
  onGrade: (r: Rating) => void;
}) {
  const [typed, setTyped] = useState("");
  const [revealed, setRevealed] = useState(false);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    setRevealed(true);
  };

  if (revealed) {
    const ok = isAcceptable(typed, expected);
    return (
      <div className="space-y-3">
        <div data-testid="answer" className="text-lg">{revealedView}</div>
        <p data-testid="hint" className={ok ? "text-green-700" : "text-red-700"}>
          {ok ? "✓ khớp" : (<>chưa khớp — đáp án: <ClickableText text={expected} /></>)}
        </p>
        <GradeBar onGrade={onGrade} />
      </div>
    );
  }

  const input = (
    <input
      type="text"
      aria-label={label}
      autoFocus
      autoComplete="off"
      autoCapitalize="off"
      spellCheck={false}
      value={typed}
      onChange={(e) => setTyped(e.target.value)}
      className="mx-1 inline-block min-w-[8rem] border-b-2 border-blue-500 bg-transparent px-1 focus:outline-none"
    />
  );

  return (
    <form onSubmit={submit} className="space-y-3">
      {blankInput ? <div data-testid="front" className="text-lg">{blankInput(input)}</div> : (
        <>
          <div data-testid="front" className="text-lg">{front}</div>
          <div>{input}</div>
        </>
      )}
      <button type="submit" className="rounded bg-blue-600 px-4 py-2 text-white focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-400">
        Kiểm tra
      </button>
    </form>
  );
}
