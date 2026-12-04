import { apiRequest } from './client';
import { postEventStream } from './stream';
import type { TutorDelta, TutorMessage, TutorReply } from './types';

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

/** Intermediate event of `POST /attempts/{id}/tutor/stream`. */
const DELTA_EVENT = 'delta';

/**
 * Asks the tutor a question and receives the reply as it is written (TUT-05).
 *
 * @param attemptId - Attempt identifier.
 * @param question - The student's question.
 * @param onDelta - Called with each piece of text, ready to display.
 * @returns The stored reply, its sources and the sanitized payload sent to the model.
 * @throws {ApiError} With `llm_unavailable` when the model cannot be reached, or
 *   `network_error` when the stream is cut.
 */
export function streamTutor(
  attemptId: number,
  question: string,
  onDelta: (text: string) => void,
): Promise<TutorReply> {
  return postEventStream<TutorReply>(
    `/attempts/${attemptId}/tutor/stream`,
    { question },
    DELTA_EVENT,
    (data) => onDelta((data as TutorDelta).text),
  );
}
