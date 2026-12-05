import { useCallback, useEffect, useState } from 'react';
import {
  fetchAssistantMessages,
  startAssistantConversation,
  streamAssistant,
  type AssistantStreamHandlers,
} from '../../api/assistant';
import type {
  AssistantMessage,
  AssistantRequest,
  AssistantStatus,
  Citation,
  SentMessage,
} from '../../api/types';

/** Conversation part of the assistant state. */
export interface AssistantConversation {
  messages: AssistantMessage[];
  sources: Record<string, Citation>;
  lastSent: SentMessage[] | null;
  pending: boolean;
  status: AssistantStatus | null;
  draft: string | null;
  error: unknown;
  send: (
    request: AssistantRequest,
    onActions: AssistantStreamHandlers['onActions'],
  ) => Promise<void>;
  startNew: () => Promise<void>;
}

/**
 * Builds the message shown while the server has not stored it yet.
 *
 * @param request - Sent request.
 * @returns A temporary user message with a negative id.
 */
function optimisticMessage(request: AssistantRequest): AssistantMessage {
  return {
    id: -Date.now(),
    role: 'user',
    content: request.message,
    page_path: request.page.path,
    citations: [],
    actions: [],
    model: null,
    created_at: new Date().toISOString(),
  };
}

/**
 * Loads and extends the user's conversation with the assistant; replies stream
 * into `draft`, tool use into `status` (AST-01).
 *
 * @returns Messages, sources, last payload, progress and the actions.
 */
export function useAssistantConversation(): AssistantConversation {
  const [messages, setMessages] = useState<AssistantMessage[]>([]);
  const [sources, setSources] = useState<Record<string, Citation>>({});
  const [lastSent, setLastSent] = useState<SentMessage[] | null>(null);
  const [pending, setPending] = useState(false);
  const [status, setStatus] = useState<AssistantStatus | null>(null);
  const [draft, setDraft] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    let active = true;
    fetchAssistantMessages()
      .then((loaded) => active && setMessages(loaded))
      .catch((caught: unknown) => active && setError(caught));
    return () => {
      active = false;
    };
  }, []);

  const send = useCallback(
    async (request: AssistantRequest, onActions: AssistantStreamHandlers['onActions']) => {
      setMessages((current) => [...current, optimisticMessage(request)]);
      setPending(true);
      setError(null);
      try {
        const reply = await streamAssistant(request, {
          onStatus: setStatus,
          onActions,
          onDelta: (text) => {
            setStatus(null);
            setDraft((current) => (current ?? '') + text);
          },
        });
        setMessages((current) => [...current, reply.message]);
        setSources((current) => ({
          ...current,
          ...Object.fromEntries(reply.sources.map((source) => [source.citation, source])),
        }));
        setLastSent(reply.sent_to_model);
      } catch (caught) {
        setError(caught);
      } finally {
        setDraft(null);
        setStatus(null);
        setPending(false);
      }
    },
    [],
  );

  const startNew = useCallback(async () => {
    setError(null);
    try {
      await startAssistantConversation();
      setMessages([]);
      setLastSent(null);
    } catch (caught) {
      setError(caught);
    }
  }, []);

  return { messages, sources, lastSent, pending, status, draft, error, send, startNew };
}
