import type { QueueCard } from "../../api/types";
import { ClickableText } from "../../dictionary/ClickableText";
import type { Rating } from "../GradeBar";
import { TypedCard } from "./TypedCard";

export function EnViCard({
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
      expected={vietnamese}
      label="Nhập nghĩa tiếng Việt"
      expectedInteractive={false}
      onGrade={onGrade}
      onSuspend={onSuspend}
      front={<ClickableText text={english} />}
      revealed={<ClickableText text={vietnamese} interactive={false} />}
    />
  );
}
