import { parseServerEvents } from '../lib/sse';
import { ApiError, apiFetch, isErrorBody, networkError } from './client';

/** Event names shared by every streamed endpoint. */
const FINAL_EVENTS = { done: 'done', error: 'error' } as const;

/**
 * Posts a JSON body to a server-sent events endpoint and reads the stream until
 * its `done` event (TUT-05, generation progress).
 *
 * @param path - Route under `/api`.
 * @param body - JSON request body.
 * @param partialEvent - Name of the intermediate events (`delta`, `progress`).
 * @param onPartial - Called with the parsed data of each intermediate event.
 * @returns The data of the `done` event.
 * @throws {ApiError} With the server's error body for an `error` event, a normal HTTP
 *   error before the stream starts, or `network_error` when the stream is cut.
 */
export async function postEventStream<TDone>(
  path: string,
  body: unknown,
  partialEvent: string,
  onPartial: (data: unknown) => void,
): Promise<TDone> {
  const response = await apiFetch(path, { method: 'POST', body });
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
      if (event === partialEvent) onPartial(payload);
      if (event === FINAL_EVENTS.done) return payload as TDone;
      if (event === FINAL_EVENTS.error && isErrorBody(payload)) {
        throw new ApiError(response.status, { ...payload, details: payload.details ?? [] });
      }
    }
  }
}
