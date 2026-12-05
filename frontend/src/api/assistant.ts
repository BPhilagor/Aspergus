import { apiRequest } from './client';
import { postEventStream } from './stream';
import type {
  AssistantAction,
  AssistantMessage,
  AssistantReply,
  AssistantRequest,
  AssistantStatus,
} from './types';

/** Intermediate events of `POST /assistant/stream`. */
const EVENTS = { status: 'status', actions: 'actions', delta: 'delta' } as const;

/** Callbacks of `streamAssistant`, one per intermediate event. */
export interface AssistantStreamHandlers {
  /** The planner reads a page or the course. */
  onStatus: (status: AssistantStatus) => void;
  /** Checked actions to run now, before the reply is written. */
  onActions: (actions: AssistantAction[]) => void;
  /** A piece of the reply, ready to display. */
  onDelta: (text: string) => void;
}

/**
 * Loads the current conversation with the assistant.
 *
 * @returns The messages, oldest first.
 * @throws {ApiError} When the user is not logged in.
 */
export function fetchAssistantMessages(): Promise<AssistantMessage[]> {
  return apiRequest<AssistantMessage[]>('/assistant/messages');
}

/**
 * Starts a new, empty conversation; the old one is kept on the server.
 *
 * @throws {ApiError} When the user is not logged in.
 */
export async function startAssistantConversation(): Promise<void> {
  await apiRequest<unknown>('/assistant/conversations', { method: 'POST' });
}

/**
 * Sends a message with the current page and shared forms, and follows the reply
 * as it is planned and written (AST-01).
 *
 * @param request - Message, page and shared forms.
 * @param handlers - Called for tool statuses, actions and reply pieces.
 * @returns The stored reply, its sources and the sanitized payload sent to the model.
 * @throws {ApiError} With `llm_unavailable` when the model cannot be reached, or
 *   `network_error` when the stream is cut.
 */
export function streamAssistant(
  request: AssistantRequest,
  handlers: AssistantStreamHandlers,
): Promise<AssistantReply> {
  return postEventStream<AssistantReply>('/assistant/stream', request, {
    [EVENTS.status]: (data) => handlers.onStatus(data as AssistantStatus),
    [EVENTS.actions]: (data) =>
      handlers.onActions((data as { actions: AssistantAction[] }).actions),
    [EVENTS.delta]: (data) => handlers.onDelta((data as { text: string }).text),
  });
}
