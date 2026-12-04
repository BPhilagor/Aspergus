import { useEffect, useState } from 'react';
import { fetchTutorMessages, streamTutor } from '../../api/tutor';
import type { Citation, SentMessage, TutorMessage } from '../../api/types';

/** State and actions of the tutor panel. */
export interface TutorState {
  messages: TutorMessage[];
  /** Sources resolved during this visit, by citation label. */
  sources: Record<string, Citation>;
  /** Exact sanitized messages sent with the last question (PRIV-03). */
  lastSent: SentMessage[] | null;
  pending: boolean;
  /** Reply being written while it streams, `null` otherwise (TUT-05). */
  draft: string | null;
  error: unknown;
  ask: (question: string) => Promise<void>;
}

/**
 * Loads and extends the tutor conversation of one attempt (TUT-01); replies
 * stream into `draft` as they are written (TUT-05).
 * Mount it with `key={attemptId}` so it resets for each exercise.
 *
 * @param attemptId - Attempt the conversation is about.
 * @returns Messages, sources, last payload, status and the `ask` action.
 */
export function useTutor(attemptId: number): TutorState {
  const [messages, setMessages] = useState<TutorMessage[]>([]);
  const [sources, setSources] = useState<Record<string, Citation>>({});
  const [lastSent, setLastSent] = useState<SentMessage[] | null>(null);
  const [pending, setPending] = useState(false);
  const [draft, setDraft] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    let active = true;
    fetchTutorMessages(attemptId)
      .then((loaded) => active && setMessages(loaded))
      .catch((caught: unknown) => active && setError(caught));
    return () => {
      active = false;
    };
  }, [attemptId]);

  async function ask(question: string) {
    const optimistic: TutorMessage = {
      id: -Date.now(),
      role: 'student',
      content: question,
      citations: [],
      model: null,
      created_at: new Date().toISOString(),
    };
    setMessages((current) => [...current, optimistic]);
    setPending(true);
    setError(null);
    try {
      const reply = await streamTutor(attemptId, question, (text) =>
        setDraft((current) => (current ?? '') + text),
      );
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
      setPending(false);
    }
  }

  return { messages, sources, lastSent, pending, draft, error, ask };
}
