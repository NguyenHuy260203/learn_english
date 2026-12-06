import { useState } from "react";
import type { QueueCard } from "../../api/types";
import { Button } from "../../components/ui/Button";
import { ClickableText } from "../../dictionary/ClickableText";
import { GradeBar, type Rating } from "../GradeBar";
import { SuspendRow } from "../SuspendRow";

/** Split example around the (case-insensitive) first substring match of term; null when no match. */
function splitExample(example: string, term: string): { before: string; match: string; after: string } | null {
  if (!term) return null;
  const idx = example.toLowerCase().indexOf(term.toLowerCase());
  if (idx < 0) return null;
  const end = idx + term.length;
  return { before: example.slice(0, idx), match: example.slice(idx, end), after: example.slice(end) };
}

export function TermDefCard({
  card,
  onGrade,
  onSuspend,
}: {
  card: QueueCard;
  onGrade: (r: Rating) => void;
  onSuspend?: () => void;
}) {
  const [revealed, setRevealed] = useState(false);
  const definition = String(card.payload.definition_vi ?? "");
  const example = String(card.payload.example ?? "");
  const exampleSource = String(card.payload.example_source ?? "");
  const sources = Array.isArray(card.payload.sources) ? (card.payload.sources as unknown[]).map(String) : [];
  const seg = splitExample(example, card.term);

  return (
    <div className="space-y-3">
      <div data-testid="front" className="text-2xl font-semibold text-slate-900">
        <ClickableText text={card.term} />
      </div>
      {!revealed ? (
        <Button type="button" variant="primary" autoFocus onClick={() => setRevealed(true)}>
          Hiện đáp án
        </Button>
      ) : (
        <>
          <div data-testid="answer" className="text-lg">
            <ClickableText text={definition} interactive={false} />
          </div>
          {example && (
            <div data-testid="example" className="text-base text-slate-700">
              {seg ? (
                <>
                  {seg.before}
                  <strong data-testid="example-term" className="font-semibold text-slate-900">
                    {seg.match}
                  </strong>
                  {seg.after}
                </>
              ) : (
                example
              )}
            </div>
          )}
          {exampleSource && (
            <div data-testid="example-source" className="text-xs text-slate-500">
              {exampleSource}
            </div>
          )}
          <div className="text-sm text-slate-500">
            <span data-testid="kind">{card.kind}</span>
            {sources.length > 0 && <span data-testid="sources"> · {sources.join(", ")}</span>}
          </div>
          <GradeBar onGrade={onGrade} />
          {onSuspend && <SuspendRow onSuspend={onSuspend} />}
        </>
      )}
    </div>
  );
}
