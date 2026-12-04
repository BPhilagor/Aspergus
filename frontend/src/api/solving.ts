import { apiRequest } from './client';
import type { AnswerResult, Hint, NextExercise, SessionOverview } from './types';

/**
 * Gets the next unanswered exercise of a session, resuming a pending one.
 *
 * @param sessionId - Session identifier.
 * @returns Progress and the next exercise, or `done`.
 * @throws {ApiError} When the session is not published or not visible.
 */
export function fetchNextExercise(sessionId: number): Promise<NextExercise> {
  return apiRequest<NextExercise>(`/sessions/${sessionId}/next`, { method: 'POST' });
}

/**
 * Lists every exercise of the current round, with the answer and the correction
 * of the exercises already answered (SOLVE-05).
 *
 * @param sessionId - Session identifier.
 * @returns Progress of the round and one status per exercise, in order.
 * @throws {ApiError} When the session is not published or not visible.
 */
export function fetchSessionOverview(sessionId: number): Promise<SessionOverview> {
  return apiRequest<SessionOverview>(`/sessions/${sessionId}/overview`);
}

/**
 * Starts a session again from its first exercise, whatever the previous score
 * (SOLVE-07). Earlier answers stay in the statistics.
 *
 * @param sessionId - Session identifier.
 * @returns The first exercise of the new round, with the scores of earlier rounds.
 * @throws {ApiError} When the session is not published or not visible.
 */
export function restartSession(sessionId: number): Promise<NextExercise> {
  return apiRequest<NextExercise>(`/sessions/${sessionId}/restart`, { method: 'POST' });
}

/**
 * Submits an answer, checked server-side.
 *
 * @param attemptId - Attempt being answered.
 * @param answer - Number or option id.
 * @returns Correctness, expected answer and explanation.
 * @throws {ApiError} With `validation_error` when the answer is not a number.
 */
export function submitAnswer(attemptId: number, answer: string): Promise<AnswerResult> {
  return apiRequest<AnswerResult>(`/attempts/${attemptId}/answer`, {
    method: 'POST',
    body: { answer },
  });
}

/**
 * Reveals the next hint of the current exercise.
 *
 * @param attemptId - Attempt identifier.
 * @returns The hint and how many remain.
 * @throws {ApiError} When no hint is left.
 */
export function revealHint(attemptId: number): Promise<Hint> {
  return apiRequest<Hint>(`/attempts/${attemptId}/hint`, { method: 'POST' });
}
