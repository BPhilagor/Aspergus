import { useCallback, useEffect, useState } from 'react';
import { fetchNextExercise, restartSession, revealHint, submitAnswer } from '../../api/solving';
import type { AnswerResult, NextExercise } from '../../api/types';

/** State and actions of the exercise player. */
export interface PlayerState {
  next: NextExercise | null;
  result: AnswerResult | null;
  hints: string[];
  error: unknown;
  busy: boolean;
  answer: (value: string) => Promise<void>;
  hint: () => Promise<void>;
  proceed: () => Promise<void>;
  /** Starts the session again from its first exercise. */
  restart: () => Promise<void>;
}

/**
 * Drives a student through a session: load the next exercise, reveal hints,
 * submit an answer, show feedback, then move on (SOLVE-01..05), and restart
 * the session for a new round (SOLVE-07).
 *
 * @param sessionId - Session being solved.
 * @returns The current state and actions.
 */
export function usePlayer(sessionId: number): PlayerState {
  const [next, setNext] = useState<NextExercise | null>(null);
  const [result, setResult] = useState<AnswerResult | null>(null);
  const [hints, setHints] = useState<string[]>([]);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const run = useCallback(async (action: () => Promise<void>) => {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }, []);

  const show = useCallback((loaded: NextExercise) => {
    setNext(loaded);
    setHints(loaded.revealed_hints);
    setResult(null);
  }, []);

  const load = useCallback(async () => show(await fetchNextExercise(sessionId)), [sessionId, show]);
  const restart = useCallback(async () => show(await restartSession(sessionId)), [sessionId, show]);

  useEffect(() => {
    let active = true;
    fetchNextExercise(sessionId)
      .then((loaded) => active && (setNext(loaded), setHints(loaded.revealed_hints)))
      .catch((caught: unknown) => active && setError(caught));
    return () => {
      active = false;
    };
  }, [sessionId]);

  const answer = (value: string) =>
    run(async () => {
      if (next?.attempt_id == null) return;
      const checked = await submitAnswer(next.attempt_id, value);
      setResult(checked);
      setNext({
        ...next,
        answered: next.answered + 1,
        correct: next.correct + (checked.correct ? 1 : 0),
      });
    });

  const hint = () =>
    run(async () => {
      if (next?.attempt_id == null) return;
      const revealed = await revealHint(next.attempt_id);
      setHints((current) => [...current, revealed.hint]);
    });

  return {
    next,
    result,
    hints,
    error,
    busy,
    answer,
    hint,
    proceed: () => run(load),
    restart: () => run(restart),
  };
}
