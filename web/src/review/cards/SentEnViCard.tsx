import { useState } from "react";
import type { QueueCard } from "../../api/types";
import { Button } from "../../components/ui/Button";
import { ClickableText } from "../../dictionary/ClickableText";
import { GradeBar, type Rating } from "../GradeBar";
import { SuspendRow } from "../SuspendRow";

export function SentEnViCard({
  card,
  onGrade,
  onSuspend,
}: {
  card: QueueCard;
  onGrade: (r: Rating) => void;
  onSuspend?: () => void;
}) {
  const [revealed, setRevealed] = useState(false);
  const example = String(card.payload.example ?? "");
  const exampleVi = String(card.payload.example_vi ?? "");
  const exampleSource = String(card.payload.example_source ?? "");
  const collocationVi = String(card.payload.definition_vi ?? "");
  const sources = Array.isArray(card.payload.sources) ? (card.payload.sources as unknown[]).map(String) : [];

  return (
    <div className="space-y-3">
      <div data-testid="front" className="text-2xl font-semibold text-slate-900 max-w-prose">
        <ClickableText text={example} />
      </div>
      {!revealed ? (
        <Button type="button" variant="primary" autoFocus onClick={() => setRevealed(true)}>
          Hiện đáp án
        </Button>
      ) : (
        <>
          {exampleVi && (
            <div data-testid="answer" className="text-lg max-w-prose">
              <ClickableText text={exampleVi} interactive={false} />
            </div>
          )}
          {card.term && (
            <div>
              <strong data-testid="collocation" className="text-base font-semibold text-slate-900">
                <ClickableText text={card.term} />
              </strong>
              {collocationVi && (
                <div data-testid="collocation-vi" className="text-sm text-slate-600">
                  {collocationVi}
                </div>
              )}
            </div>
          )}
          {exampleSource && (
            <div data-testid="example-source" className="text-xs text-slate-500">
              {exampleSource}
            </div>
          )}
          <div className="text-sm text-slate-500">
            {sources.length > 0 && <span data-testid="sources">{sources.join(", ")}</span>}
          </div>
          <GradeBar onGrade={onGrade} />
          {onSuspend && <SuspendRow onSuspend={onSuspend} />}
        </>
      )}
    </div>
  );
}
