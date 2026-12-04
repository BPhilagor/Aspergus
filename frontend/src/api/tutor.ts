import { apiRequest } from './client';
import type { TutorMessage, TutorReply } from './types';

/**
 * Loads the tutor conversation about an attempt.
 *
 * @param attemptId - Attempt identifier.
 * @returns The messages, oldest first.
 * @throws {ApiError} When the attempt is not the student's.
 */
export function fetchTutorMessages(attemptId: number): Promise<TutorMessage[]> {
  return apiRequest<TutorMessage[]>(`/attempts/${attemptId}/tutor`);
}

/**
 * Asks the tutor a question about the current exercise.
 *
 * @param attemptId - Attempt identifier.
 * @param question - The student's question.
 * @returns The reply, its sources and the sanitized payload sent to the model.
 * @throws {ApiError} With `llm_unavailable` when the model cannot be reached.
 */
export function askTutor(attemptId: number, question: string): Promise<TutorReply> {
  return apiRequest<TutorReply>(`/attempts/${attemptId}/tutor`, {
    method: 'POST',
    body: { question },
  });
}
