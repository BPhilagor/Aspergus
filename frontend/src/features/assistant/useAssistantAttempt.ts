import { useEffect } from 'react';
import { useAssistant } from './assistantContext';

/**
 * Tells the assistant which exercise the player shows, so its replies follow the
 * tutor rules (TUT-01..04); cleared when the player unmounts.
 *
 * @param attemptId - Current attempt, or `null` when no exercise is pending.
 */
export function useAssistantAttempt(attemptId: number | null): void {
  const { setAttempt } = useAssistant();
  useEffect(() => {
    setAttempt(attemptId);
    return () => setAttempt(null);
  }, [attemptId, setAttempt]);
}
