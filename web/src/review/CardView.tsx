import type { QueueCard } from "../api/types";
import type { Rating } from "./GradeBar";
import { TermDefCard } from "./cards/TermDefCard";
import { ClozeCard } from "./cards/ClozeCard";
import { EnViCard } from "./cards/EnViCard";
import { ViEnCard } from "./cards/ViEnCard";
import { SentEnViCard } from "./cards/SentEnViCard";

export function CardView({
  card,
  onGrade,
  onSuspend,
}: {
  card: QueueCard;
  onGrade: (r: Rating) => void;
  /** When provided, a "Biết rồi" row renders below the GradeBar after reveal. */
  onSuspend?: () => void;
}) {
  switch (card.template) {
    case "term_def":
      return <TermDefCard key={card.card_id} card={card} onGrade={onGrade} onSuspend={onSuspend} />;
    case "cloze":
      return <ClozeCard key={card.card_id} card={card} onGrade={onGrade} onSuspend={onSuspend} />;
    case "en_vi":
      return <EnViCard key={card.card_id} card={card} onGrade={onGrade} onSuspend={onSuspend} />;
    case "vi_en":
      return <ViEnCard key={card.card_id} card={card} onGrade={onGrade} onSuspend={onSuspend} />;
    case "sent_en_vi":
      return <SentEnViCard key={card.card_id} card={card} onGrade={onGrade} onSuspend={onSuspend} />;
    default:
      return <p role="alert">Không hỗ trợ loại thẻ: {card.template}</p>;
  }
}
