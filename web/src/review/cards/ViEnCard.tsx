import type { QueueCard } from "../../api/types";
import { ClickableText } from "../../dictionary/ClickableText";
import type { Rating } from "../GradeBar";
import { TypedCard } from "./TypedCard";

export function ViEnCard({
  card,
  onGrade,
  onSuspend,
}: {
  card: QueueCard;
  onGrade: (r: Rating) => void;
  onSuspend?: () => void;
}) {
  const english = String(card.payload.english ?? "");
  const vietnamese = String(card.payload.vietnamese ?? "");
  return (
    <TypedCard
      expected={english}
      label="Nhập câu tiếng Anh"
      onGrade={onGrade}
      onSuspend={onSuspend}
      front={<ClickableText text={vietnamese} interactive={false} />}
      revealed={<ClickableText text={english} />}
    />
  );
}
