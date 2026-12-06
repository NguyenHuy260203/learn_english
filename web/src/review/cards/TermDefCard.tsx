import { useState } from "react";
import type { QueueCard } from "../../api/types";
import { Button } from "../../components/ui/Button";
import { ClickableText } from "../../dictionary/ClickableText";
import { GradeBar, type Rating } from "../GradeBar";

export function TermDefCard({ card, onGrade }: { card: QueueCard; onGrade: (r: Rating) => void }) {
  const [revealed, setRevealed] = useState(false);
  const definition = String(card.payload.definition_vi ?? "");
  const sources = Array.isArray(card.payload.sources) ? (card.payload.sources as unknown[]).map(String) : [];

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
            <ClickableText text={definition} />
          </div>
          <div className="text-sm text-slate-500">
            <span data-testid="kind">{card.kind}</span>
            {sources.length > 0 && <span data-testid="sources"> · {sources.join(", ")}</span>}
          </div>
          <GradeBar onGrade={onGrade} />
        </>
      )}
    </div>
  );
}
