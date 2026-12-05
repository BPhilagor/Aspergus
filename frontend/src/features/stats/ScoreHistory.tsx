import { useTranslation } from 'react-i18next';
import { MISSING_BAR_CLASSES, OUTCOME_BAR_CLASSES, outcomeOf, toPercent } from './mastery';

/** Height of a wrong attempt's bar, so that it stays visible. */
const MIN_BAR_PERCENT = 15;
/** Height of a missing attempt's bar: full, in grey, so it never reads as a wrong one. */
const MISSING_BAR_PERCENT = 100;

/**
 * Small histogram of the attempts that count for a skill, oldest first (STAT-01, D-59):
 * one colored bar per answered attempt, its height showing the score, then one grey
 * bar per attempt still missing to reach the number required.
 *
 * @param props.history - Scores (0–1) of the last answered attempts, at most `required`.
 * @param props.required - Attempts needed to validate the skill.
 */
export function ScoreHistory({ history, required }: { history: number[]; required: number }) {
  const { t } = useTranslation();
  const missing = Math.max(0, required - history.length);
  const label = t('stats.historyLabel', {
    done: history.length,
    required,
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
      {Array.from({ length: missing }, (_, index) => (
        <span
          key={`missing-${index}`}
          className={`w-1.5 rounded-sm ${MISSING_BAR_CLASSES}`}
          style={{ height: `${MISSING_BAR_PERCENT}%` }}
        />
      ))}
    </span>
  );
}
