import { motion, useReducedMotion } from 'motion/react';
import { useTranslation } from 'react-i18next';
import { useElapsedSeconds } from '../lib/useElapsedSeconds';

/** Duration of one sweep of the activity bar, in seconds. */
const SWEEP_DURATION_S = 1.4;
/** Start and end positions of the moving segment, relative to its own width. */
const SWEEP_FROM = '-100%';
const SWEEP_TO = '300%';

/** Props of `LlmActivity`. */
export interface LlmActivityProps {
  /** What the model is doing now; announced to screen readers when it changes. */
  label: string;
  /** Tokens received so far, when the server streams them. */
  tokens?: number;
  /** Optional explanation under the bar. */
  hint?: string;
}

/**
 * Shows that a language model is working: current step, moving bar, elapsed time
 * and, when known, the number of tokens received. Mount it only while waiting, so
 * the timer starts at zero.
 *
 * @param props - Step label, token count and hint.
 */
export function LlmActivity({ label, tokens, hint }: LlmActivityProps) {
  const { t } = useTranslation();
  const reduceMotion = useReducedMotion();
  const seconds = useElapsedSeconds();
  return (
    <div className="flex flex-col gap-2 rounded-lg bg-slate-50 p-3 text-sm">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <span role="status" className="font-medium">
          {label}
        </span>
        <span className="text-slate-500 tabular-nums">
          {tokens !== undefined && <>{t('llm.tokens', { count: tokens })} · </>}
          {t('llm.elapsed', { seconds })}
        </span>
      </div>
      <div className="h-1.5 overflow-hidden rounded-full bg-slate-200" aria-hidden="true">
        {reduceMotion ? (
          <div className="h-full w-1/3 rounded-full bg-accent" />
        ) : (
          <motion.div
            className="h-full w-1/3 rounded-full bg-accent"
            initial={{ x: SWEEP_FROM }}
            animate={{ x: SWEEP_TO }}
            transition={{ repeat: Infinity, duration: SWEEP_DURATION_S, ease: 'easeInOut' }}
          />
        )}
      </div>
      {hint && <p className="text-slate-500">{hint}</p>}
    </div>
  );
}
