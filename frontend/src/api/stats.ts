import { apiRequest } from './client';
import type { ClassStats, Diagnosis, MyProgress } from './types';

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
 * Fetches the current student's mastery per skill in a class (STAT-04).
 *
 * @param classId - Class identifier.
 * @param sessionId - Session to scope the numbers to; `null` uses the session
 *   they answered last.
 * @returns The student's per-skill results and the session they come from.
 * @throws {ApiError} When the student is not a member of the class.
 */
export function fetchMyStats(classId: number, sessionId: number | null): Promise<MyProgress> {
  return apiRequest<MyProgress>(`/classes/${classId}/stats/me${sessionQuery(sessionId)}`);
}

/**
 * Asks the diagnosis agent for a short summary of the class gaps (STAT-03).
 *
 * @param classId - Class identifier.
 * @returns The summary, the model ID and the sanitized payload.
 * @throws {ApiError} When the class has no answers yet or the model is unavailable.
 */
export function diagnoseClass(classId: number): Promise<Diagnosis> {
  return apiRequest<Diagnosis>(`/classes/${classId}/diagnosis`, { method: 'POST' });
}
