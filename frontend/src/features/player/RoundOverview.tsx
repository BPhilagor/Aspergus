import { useTranslation } from 'react-i18next';
import type { ExerciseStatus, SessionOverview } from '../../api/types';

const CHIP_STYLES = {
  correct: 'bg-green-100 text-green-800 ring-green-300',
  wrong: 'bg-red-100 text-red-800 ring-red-300',
  todo: 'bg-slate-100 text-slate-600 ring-slate-200',
} as const;

/**
 * Colour of a chip, from the status of its exercise.
 *
 * @param item - Status of one exercise of the round.
 * @returns Tailwind classes.
 */
function chipStyle(item: ExerciseStatus): string {
  if (!item.answered) return CHIP_STYLES.todo;
  return item.correct ? CHIP_STYLES.correct : CHIP_STYLES.wrong;
}

/**
 * Status label of a chip: correct, wrong or not answered yet.
 *
 * @param item - Status of one exercise of the round.
 * @returns A translation key.
 */
function statusKey(item: ExerciseStatus): string {
  if (!item.answered) return 'player.status.todo';
  return item.correct ? 'player.status.correct' : 'player.status.wrong';
}

interface RoundOverviewProps {
  overview: SessionOverview;
  selected: ExerciseStatus | null;
  onSelect: (item: ExerciseStatus) => void;
}

/**
 * Every exercise of the current round, in order (SOLVE-05). Answered chips open
 * the answer and its correction; the others stay closed.
 *
 * @param props.overview - Overview of the current round.
 * @param props.selected - Exercise shown in the review panel, or `null`.
 * @param props.onSelect - Called when the student opens an answered exercise.
 */
export function RoundOverview({ overview, selected, onSelect }: RoundOverviewProps) {
  const { t } = useTranslation();
  if (overview.total === 0) return null;
  return (
    <div className="flex flex-wrap items-center gap-3">
      <h2 className="text-sm font-medium text-slate-600">
        {t('player.round', { number: overview.round_number })}
      </h2>
      <ul className="flex flex-wrap gap-2">
        {overview.items.map((item) => (
          <li key={item.position}>
            <button
              type="button"
              disabled={!item.answered}
              aria-pressed={selected?.position === item.position}
              aria-label={t('player.exerciseChip', {
                number: item.position + 1,
                status: t(statusKey(item)),
              })}
              onClick={() => onSelect(item)}
              className={`h-9 w-9 rounded-full text-sm font-semibold ring-1 transition-colors hover:ring-2 disabled:cursor-default ${chipStyle(item)}`}
            >
              {item.position + 1}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
