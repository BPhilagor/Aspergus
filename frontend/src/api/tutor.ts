import { parseServerEvents } from '../lib/sse';
import { ApiError, apiFetch, apiRequest, isErrorBody, networkError } from './client';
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

/** Events of `POST /attempts/{id}/tutor/stream`. */
const STREAM_EVENTS = { delta: 'delta', done: 'done', error: 'error' } as const;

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
export async function streamTutor(
  attemptId: number,
  question: string,
  onDelta: (text: string) => void,
): Promise<TutorReply> {
  const response = await apiFetch(`/attempts/${attemptId}/tutor/stream`, {
    method: 'POST',
    body: { question },
  });
  if (!response.body) throw networkError();
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = '';
  for (;;) {
    const { done, value } = await reader.read();
    if (done) throw networkError();
    const parsed = parseServerEvents(buffer + value);
    buffer = parsed.rest;
    for (const { event, data } of parsed.events) {
      const payload: unknown = JSON.parse(data);
      if (event === STREAM_EVENTS.delta) onDelta((payload as TutorDelta).text);
      if (event === STREAM_EVENTS.done) return payload as TutorReply;
      if (event === STREAM_EVENTS.error && isErrorBody(payload)) {
        throw new ApiError(response.status, { ...payload, details: payload.details ?? [] });
      }
    }
  }
}
