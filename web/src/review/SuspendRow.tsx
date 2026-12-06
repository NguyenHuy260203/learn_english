import { Button } from "../components/ui/Button";

/**
 * "Biết rồi" suspend row — rendered on its own row BELOW the GradeBar, only after the
 * answer is revealed. Deliberately low-key (secondary, dimmed) so it can't be mistaken
 * for a grade button. Suspend never awards a rating.
 */
export function SuspendRow({ onSuspend }: { onSuspend: () => void }) {
  return (
    <div className="flex flex-col items-center gap-1 pt-1">
      <Button
        type="button"
        variant="secondary"
        size="sm"
        data-testid="know-card"
        aria-label="Biết rồi — không ôn lại thẻ này nữa"
        className="border-accent-200 text-accent-700 hover:bg-accent-50 hover:text-accent-800"
        onClick={onSuspend}
      >
        Biết rồi
      </Button>
      <span className="text-xs text-slate-500">Không ôn lại thẻ này nữa</span>
    </div>
  );
}
