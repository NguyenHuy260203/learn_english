import { useState } from "react";
import type { QueueCard } from "../../api/types";
import { ClickableText } from "../../dictionary/ClickableText";
import { GradeBar, type Rating } from "../GradeBar";

export function TermDefCard({ card, onGrade }: { card: QueueCard; onGrade: (r: Rating) => void }) {
  const [revealed, setRevealed] = useState(false);
  const definition = String(card.payload.definition_vi ?? "");
  const sources = Array.isArray(card.payload.sources) ? (card.payload.sources as unknown[]).map(String) : [];

  return (
    <div className="space-y-3">
      <div data-testid="front" className="text-2xl font-semibold">
        <ClickableText text={card.term} />
      </div>
      {!revealed ? (
        <button
          type="button"
          autoFocus
          onClick={() => setRevealed(true)}
          className="rounded bg-blue-600 px-4 py-2 text-white focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-400"
        >
          Hiện đáp án
        </button>
      ) : (
        <>
          <div data-testid="answer" className="text-lg">
            <ClickableText text={definition} />
          </div>
          <div className="text-sm text-gray-500">
            <span data-testid="kind">{card.kind}</span>
            {sources.length > 0 && <span data-testid="sources"> · {sources.join(", ")}</span>}
          </div>
          <GradeBar onGrade={onGrade} />
        </>
      )}
    </div>
  );
}
