import { useTranslation } from 'react-i18next';
import { OUTCOME_BAR_CLASSES, outcomeOf, toPercent } from './mastery';

/** Height of a wrong attempt's bar, so that it stays visible. */
const MIN_BAR_PERCENT = 15;

/**
 * Small histogram of a student's recent attempts on a skill, oldest first
 * (STAT-01): one bar per attempt, its height and color showing the score.
 *
 * @param props.history - Attempt scores between 0 and 1.
 */
export function ScoreHistory({ history }: { history: number[] }) {
  const { t } = useTranslation();
  const label = t('stats.historyLabel', {
    outcomes: history.map((score) => t(`stats.outcome.${outcomeOf(score)}`)).join(', '),
  });
  return (
    <span role="img" aria-label={label} title={label} className="flex h-5 items-end gap-px">
      {history.map((score, index) => (
        <span
          key={index}
          className={`w-1.5 rounded-sm ${OUTCOME_BAR_CLASSES[outcomeOf(score)]}`}
          style={{ height: `${Math.max(MIN_BAR_PERCENT, toPercent(score))}%` }}
        />
      ))}
    </span>
  );
}
