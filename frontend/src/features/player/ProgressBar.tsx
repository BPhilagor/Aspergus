import { motion, useReducedMotion } from 'motion/react';
import { useTranslation } from 'react-i18next';
import { progressRatio } from './progress';

const PERCENT = 100;
const FILL_DURATION_S = 0.4;

/**
 * Animated progress through the session (SOLVE-05).
 *
 * @param props.answered - Answered exercises.
 * @param props.total - Exercises in the session.
 */
export function ProgressBar({ answered, total }: { answered: number; total: number }) {
  const { t } = useTranslation();
  const reduceMotion = useReducedMotion();
  const percent = progressRatio(answered, total) * PERCENT;
  return (
    <div
      role="progressbar"
      aria-label={t('player.progress', { answered, total })}
      aria-valuemin={0}
      aria-valuemax={total}
      aria-valuenow={answered}
      className="h-3 w-full overflow-hidden rounded-full bg-slate-200"
    >
      <motion.div
        className="h-full rounded-full bg-accent"
        initial={false}
        animate={{ width: `${percent}%` }}
        transition={{ duration: reduceMotion ? 0 : FILL_DURATION_S }}
      />
    </div>
  );
}
