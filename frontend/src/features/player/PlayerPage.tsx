import { CourseTranslationGate } from '../translation/CourseTranslationGate';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { ErrorMessage } from '../../components/ErrorMessage';
import { sessionPath } from '../../lib/constants';
import { useNumericParam } from '../../lib/useNumericParam';
import type { ExerciseStatus } from '../../api/types';
import { AnswerForm } from './AnswerForm';
import { FeedbackPanel } from './FeedbackPanel';
import { ReviewPanel } from './ReviewPanel';
import { RestartControl } from './RestartControl';
import { RoundOverview } from './RoundOverview';
import { useAssistant } from '../assistant/assistantContext';
import { useAssistantAttempt } from '../assistant/useAssistantAttempt';
import { ProgressBar } from './ProgressBar';
import { usePlayer } from './usePlayer';

const SLIDE_OFFSET_PX = 24;

/** Invitation to ask the global assistant, which follows the tutor rules here (TUT-01, AST-01). */
function ExerciseHelp() {
  const { t } = useTranslation();
  const { setOpen } = useAssistant();
  return (
    <aside className="flex flex-col gap-3 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
      <h2 className="text-lg font-semibold">{t('assistant.exerciseHelpTitle')}</h2>
      <p className="text-sm text-slate-500">{t('assistant.exerciseHelp')}</p>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="self-start rounded-lg bg-accent px-4 py-2 font-semibold text-white hover:brightness-110"
      >
        ✨ {t('assistant.askAboutExercise')}
      </button>
    </aside>
  );
}

/**
 * Student exercise player: one exercise at a time with hints and feedback (UI-07),
 * in the student's language (D-66).
 */
export function PlayerPage() {
  const sessionId = useNumericParam('sessionId');
  return (
    <CourseTranslationGate sessionId={sessionId}>
      <SessionPlayer sessionId={sessionId} />
    </CourseTranslationGate>
  );
}

/** The player of one session, once its texts are in the student's language. */
function SessionPlayer({ sessionId }: { sessionId: number }) {
  const { t } = useTranslation();
  const reduceMotion = useReducedMotion();
  const { next, overview, result, hints, error, busy, answer, hint, proceed, restart } =
    usePlayer(sessionId);
  const [review, setReview] = useState<ExerciseStatus | null>(null);
  useAssistantAttempt(next && !review ? next.attempt_id : null);

  if (!next) {
    return error ? (
      <ErrorMessage error={error} />
    ) : (
      <p className="text-slate-500">{t('common.loading')}</p>
    );
  }

  const exercise = next.exercise;
  const slide = reduceMotion ? {} : { x: SLIDE_OFFSET_PX };
  const restartNow = () => {
    setReview(null);
    void restart();
  };
  const continueRound = () => {
    setReview(null);
    void proceed();
  };

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-4">
      <ProgressBar answered={next.answered} total={next.total} />
      {overview && overview.total > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <RoundOverview overview={overview} selected={review} onSelect={setReview} />
          <RestartControl busy={busy} onRestart={restartNow} />
        </div>
      )}
      {next.total === 0 ? (
        <section className="flex flex-col items-center gap-4 rounded-2xl bg-white p-8 text-center shadow-sm ring-1 ring-slate-200">
          <p>{t('player.noExercise')}</p>
          <Link to={sessionPath(sessionId)} className="text-accent underline">
            {t('player.backToSession')}
          </Link>
        </section>
      ) : next.done || !exercise ? (
        <section className="flex flex-col items-center gap-4 rounded-2xl bg-white p-8 text-center shadow-sm ring-1 ring-slate-200">
          <h1 className="text-2xl font-bold">{t('player.doneTitle')}</h1>
          <p>{t('player.score', { correct: next.correct, total: next.total })}</p>
          {next.previous_rounds.length > 0 && (
            <div className="text-sm text-slate-600">
              <h2 className="font-medium">{t('player.previousRounds')}</h2>
              <ul>
                {next.previous_rounds.map((round) => (
                  <li key={round.number}>
                    {t('player.roundScore', {
                      number: round.number,
                      correct: round.correct,
                      answered: round.answered,
                    })}
                  </li>
                ))}
              </ul>
            </div>
          )}
          <ErrorMessage error={error} />
          <Link to={sessionPath(sessionId)} className="text-accent underline">
            {t('player.backToSession')}
          </Link>
        </section>
      ) : (
        <div className="grid items-start gap-6 lg:grid-cols-[3fr_2fr]">
          <AnimatePresence mode="wait">
            <motion.section
              key={review ? `review-${review.position}` : next.attempt_id}
              initial={{ opacity: 0, ...slide }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, ...(reduceMotion ? {} : { x: -SLIDE_OFFSET_PX }) }}
              className="flex flex-col gap-5"
            >
              {review ? (
                <ReviewPanel item={review} onClose={() => setReview(null)} />
              ) : (
                <div className="flex flex-col gap-5 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
                  <p className="text-sm text-slate-500">
                    {t('player.position', { current: (next.position ?? 0) + 1, total: next.total })}
                  </p>
                  <h1 className="text-xl font-semibold">{exercise.prompt}</h1>
                  {hints.length > 0 && (
                    <ul className="flex flex-col gap-2" aria-label={t('player.hints')}>
                      {hints.map((text, index) => (
                        <li key={index} className="rounded-lg bg-amber-50 px-3 py-2 text-amber-900">
                          💡 {text}
                        </li>
                      ))}
                    </ul>
                  )}
                  {result ? (
                    <FeedbackPanel result={result} onNext={continueRound} />
                  ) : (
                    <>
                      <AnswerForm
                        exercise={exercise}
                        disabled={busy}
                        onSubmit={(v) => void answer(v)}
                      />
                      {hints.length < exercise.hint_count && (
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void hint()}
                          className="self-start text-sm text-accent underline"
                        >
                          {t('player.showHint')}
                        </button>
                      )}
                    </>
                  )}
                </div>
              )}
              <ErrorMessage error={error} />
            </motion.section>
          </AnimatePresence>
          {next.attempt_id !== null && !review && <ExerciseHelp />}
        </div>
      )}
    </div>
  );
}
