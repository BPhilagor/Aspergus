import { afterEach, describe, expect, it, vi } from 'vitest';
import { streamAssistant } from './assistant';
import type { AssistantRequest } from './types';

const REQUEST: AssistantRequest = {
  message: 'Hi',
  page: { path: '/classes', attempt_id: null },
  forms: [],
};

/**
 * Builds a streamed response delivering the given chunks.
 *
 * @param chunks - Body pieces, sent one by one.
 * @returns A 200 event-stream response.
 */
function streamed(chunks: string[]): Response {
  const encoder = new TextEncoder();
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk));
      controller.close();
    },
  });
  return new Response(body, { status: 200, headers: { 'Content-Type': 'text/event-stream' } });
}

describe('streamAssistant', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('relays statuses, actions and deltas split across chunks, then returns the reply', async () => {
    const reply = { message: { id: 1, content: 'Bonjour' }, sources: [], sent_to_model: [] };
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValue(
          streamed([
            'event: status\ndata: {"tool":"read_page","target":"/classes/1"}\n\n',
            'event: actions\ndata: {"actions":[{"type":"navigate","path":"/classes/1"}]}\n\n',
            'event: delta\ndata: {"text":"Bon',
            '"}\n\nevent: delta\ndata: {"text":"jour"}\n\n',
            `event: done\ndata: ${JSON.stringify(reply)}\n\n`,
          ]),
        ),
    );
    const deltas: string[] = [];
    const onStatus = vi.fn();
    const onActions = vi.fn();
    const result = await streamAssistant(REQUEST, {
      onStatus,
      onActions,
      onDelta: (text) => deltas.push(text),
    });
    expect(onStatus).toHaveBeenCalledWith({ tool: 'read_page', target: '/classes/1' });
    expect(onActions).toHaveBeenCalledWith([{ type: 'navigate', path: '/classes/1' }]);
    expect(deltas).toEqual(['Bon', 'jour']);
    expect(result).toEqual(reply);
  });

  it('throws the error event as an ApiError', async () => {
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValue(
          streamed(['event: error\ndata: {"code":"llm_unavailable","message":"down"}\n\n']),
        ),
    );
    await expect(
      streamAssistant(REQUEST, { onStatus: vi.fn(), onActions: vi.fn(), onDelta: vi.fn() }),
    ).rejects.toMatchObject({ code: 'llm_unavailable' });
  });

  it('reports a stream cut before the reply as a network error', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(streamed(['event: delta\ndata: {"text":"a"}\n\n'])),
    );
    await expect(
      streamAssistant(REQUEST, { onStatus: vi.fn(), onActions: vi.fn(), onDelta: vi.fn() }),
    ).rejects.toMatchObject({ code: 'network_error' });
  });
});
