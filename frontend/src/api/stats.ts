import { apiRequest } from './client';
import type { ClassStats, Diagnosis, PracticePlan, SessionProgress } from './types';

/**
 * Query string restricting statistics to one session; empty for the default scope.
 *
 * @param sessionId - Session to restrict to, or `null` for the latest answered one.
 * @returns A query string, or an empty one.
 */
function sessionQuery(sessionId: number | null): string {
  return sessionId === null ? '' : `?session_id=${sessionId}`;
}

/**
 * Fetches the dashboard of a class owned by the teacher (STAT-01, STAT-02).
 *
 * @param classId - Class identifier.
 * @param sessionId - Session to scope the numbers to; `null` uses the session
 *   answered most recently.
 * @returns Per-skill and per-student results, weak skills and frequent mistakes.
 * @throws {ApiError} When the class is not visible, the user is not its teacher,
 *   or the session is not in the class.
 */
export function fetchClassStats(classId: number, sessionId: number | null): Promise<ClassStats> {
  return apiRequest<ClassStats>(`/classes/${classId}/stats${sessionQuery(sessionId)}`);
}

/**
 * Fetches the current student's progress in a session and the reviews started
 * from it (STAT-04): status, mastery per skill and its evolution.
 *
 * @param sessionId - Session identifier.
 * @returns The student's progress.
 * @throws {ApiError} When the session is not visible to the student.
 */
export function fetchSessionProgress(sessionId: number): Promise<SessionProgress> {
  return apiRequest<SessionProgress>(`/sessions/${sessionId}/progress`);
}

/**
 * Asks the diagnosis agent for a short summary of the class gaps (STAT-03),
 * on the same scope as the dashboard.
 *
 * @param classId - Class identifier.
 * @param sessionId - Session to analyse; `null` uses the session answered most recently.
 * @returns The summary, the model ID and the sanitized payload.
 * @throws {ApiError} When the scope has no answers yet or the model is unavailable.
 */
export function diagnoseClass(classId: number, sessionId: number | null): Promise<Diagnosis> {
  return apiRequest<Diagnosis>(`/classes/${classId}/diagnosis${sessionQuery(sessionId)}`, {
    method: 'POST',
  });
}

/**
 * Asks Apertus to plan a practice session from the class results and creates it
 * as a draft (STAT-05), on the same scope as the dashboard.
 *
 * @param classId - Class identifier.
 * @param sessionId - Session to plan from; `null` uses the session answered most recently.
 * @returns The plan and the identifier of the draft session.
 * @throws {ApiError} When the scope has no answers yet or the model is unavailable.
 */
export function planPracticeSession(
  classId: number,
  sessionId: number | null,
): Promise<PracticePlan> {
  return apiRequest<PracticePlan>(
    `/classes/${classId}/practice-sessions${sessionQuery(sessionId)}`,
    { method: 'POST' },
  );
}
