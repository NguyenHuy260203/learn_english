import type { QueueCard } from "../api/types";
import type { Rating } from "./GradeBar";
import { TermDefCard } from "./cards/TermDefCard";
import { ClozeCard } from "./cards/ClozeCard";
import { EnViCard } from "./cards/EnViCard";
import { ViEnCard } from "./cards/ViEnCard";

export function CardView({ card, onGrade }: { card: QueueCard; onGrade: (r: Rating) => void }) {
  switch (card.template) {
    case "term_def":
      return <TermDefCard card={card} onGrade={onGrade} />;
    case "cloze":
      return <ClozeCard card={card} onGrade={onGrade} />;
    case "en_vi":
      return <EnViCard card={card} onGrade={onGrade} />;
    case "vi_en":
      return <ViEnCard card={card} onGrade={onGrade} />;
    default:
      return <p role="alert">Không hỗ trợ loại thẻ: {card.template}</p>;
  }
}
