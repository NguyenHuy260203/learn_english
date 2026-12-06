import { useState, type ReactNode } from "react";
import { Button } from "../../components/ui/Button";
import { ClickableText } from "../../dictionary/ClickableText";
import { isAcceptable } from "../tolerance";
import { GradeBar, type Rating } from "../GradeBar";
import { SuspendRow } from "../SuspendRow";

/** Shared type-then-reveal shell for cloze / en_vi / vi_en. Hint never gates the GradeBar. */
export function TypedCard({
  expected,
  label,
  front,
  blankInput,
  revealed: revealedView,
  expectedInteractive = true,
  onGrade,
  onSuspend,
}: {
  expected: string;
  label: string;
  /** Rendered above the input (null when the blank is inline). */
  front: ReactNode;
  /** Optional renderer for an inline blank; receives the input element. */
  blankInput?: (input: ReactNode) => ReactNode;
  revealed: ReactNode;
  /** false when `expected` is Vietnamese (no dictionary lookup on non-English text). */
  expectedInteractive?: boolean;
  onGrade: (r: Rating) => void;
  /** When provided, a "Biết rồi" row renders below the GradeBar after reveal. */
  onSuspend?: () => void;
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
          {ok ? "✓ khớp" : (<>chưa khớp — đáp án: <ClickableText text={expected} interactive={expectedInteractive} /></>)}
        </p>
        <GradeBar onGrade={onGrade} />
        {onSuspend && <SuspendRow onSuspend={onSuspend} />}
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
      className="mx-1 inline-block min-w-[8rem] border-b-2 border-primary-500 bg-transparent px-1 transition-colors duration-200 focus:border-primary-600 focus:outline-none"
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
      <Button type="submit" variant="primary" className="w-full sm:w-auto">
        Kiểm tra
      </Button>
    </form>
  );
}
