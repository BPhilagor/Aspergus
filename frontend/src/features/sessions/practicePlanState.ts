import type { PracticePlan } from '../../api/types';

/** Key of the practice plan in the navigation state of the session editor. */
export const PRACTICE_PLAN_STATE_KEY = 'practicePlan';

/**
 * Navigation state that opens the session editor with a practice plan.
 *
 * @param plan - Plan returned by the server.
 * @returns The state to pass to `navigate`.
 */
export function practicePlanState(plan: PracticePlan): Record<string, PracticePlan> {
  return { [PRACTICE_PLAN_STATE_KEY]: plan };
}

/**
 * Reads the practice plan of a session from the navigation state, if any.
 *
 * @param state - `location.state`, of unknown shape.
 * @param sessionId - Session shown by the editor.
 * @returns The plan of this session, or `null`.
 */
export function readPracticePlan(state: unknown, sessionId: number): PracticePlan | null {
  if (typeof state !== 'object' || state === null || !(PRACTICE_PLAN_STATE_KEY in state)) {
    return null;
  }
  const plan: unknown = state[PRACTICE_PLAN_STATE_KEY];
  if (typeof plan !== 'object' || plan === null || !('session_id' in plan)) return null;
  return plan.session_id === sessionId ? (plan as PracticePlan) : null;
}
