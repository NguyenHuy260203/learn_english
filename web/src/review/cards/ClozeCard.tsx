import type { QueueCard } from "../../api/types";
import { ClickableText } from "../../dictionary/ClickableText";
import type { Rating } from "../GradeBar";
import { splitCloze } from "../cloze";
import { TypedCard } from "./TypedCard";

export function ClozeCard({
  card,
  onGrade,
  onSuspend,
}: {
  card: QueueCard;
  onGrade: (r: Rating) => void;
  onSuspend?: () => void;
}) {
  const example = String(card.payload.example ?? "");
  const seg = splitCloze(example, card.term, Boolean(card.payload.cloze_match));

  return (
    <TypedCard
      expected={card.term}
      label="Điền cụm từ"
      onGrade={onGrade}
      onSuspend={onSuspend}
      front={<ClickableText text={example} />}
      blankInput={
        seg
          ? (input) => (
              <>
                <ClickableText text={seg.before} />
                {input}
                <ClickableText text={seg.after} />
              </>
            )
          : undefined
      }
      revealed={
        <>
          <ClickableText text={example} />
          <div className="mt-1 font-semibold tracking-tight text-slate-900">
            <ClickableText text={card.term} />
          </div>
        </>
      }
    />
  );
}
