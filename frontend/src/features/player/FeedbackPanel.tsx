import { motion, useReducedMotion } from 'motion/react';
import { useTranslation } from 'react-i18next';
import type { AnswerResult } from '../../api/types';
import { Button } from '../../components/Button';

const ENTER_SCALE = 0.95;
const SPRING_STIFFNESS = 300;
const SPRING_DAMPING = 20;

/**
 * Animated feedback after an answer, with the explanation (SOLVE-03).
 *
 * @param props.result - Server-side check result.
 * @param props.onNext - Moves to the next exercise.
 */
export function FeedbackPanel({ result, onNext }: { result: AnswerResult; onNext: () => void }) {
  const { t } = useTranslation();
  const reduceMotion = useReducedMotion();
  const tone = result.correct
    ? 'bg-green-50 text-green-900 ring-green-200'
    : 'bg-red-50 text-red-900 ring-red-200';
  return (
    <motion.section
      role="status"
      initial={reduceMotion ? false : { opacity: 0, scale: ENTER_SCALE }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ type: 'spring', stiffness: SPRING_STIFFNESS, damping: SPRING_DAMPING }}
      className={`flex flex-col gap-2 rounded-2xl p-5 ring-1 ${tone}`}
    >
      <p className="text-lg font-semibold">
        {result.correct ? `✓ ${t('player.correct')}` : `✗ ${t('player.incorrect')}`}
      </p>
      {!result.correct && <p>{t('player.expected', { expected: result.expected })}</p>}
      <p>{result.explanation}</p>
      <Button type="button" onClick={onNext} className="mt-2 self-start">
        {t('player.next')}
      </Button>
    </motion.section>
  );
}
