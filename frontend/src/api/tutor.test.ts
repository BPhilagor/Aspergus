import { afterEach, describe, expect, it, vi } from 'vitest';
import { streamTutor } from './tutor';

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

describe('streamTutor', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('relays deltas split across chunks, then returns the reply', async () => {
    const reply = { message: { id: 1, content: 'Bonjour' }, sources: [], sent_to_model: [] };
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValue(
          streamed([
            'event: delta\ndata: {"text":"Bon',
            '"}\n\nevent: delta\ndata: {"text":"jour"}\n\n',
            `event: done\ndata: ${JSON.stringify(reply)}\n\n`,
          ]),
        ),
    );
    const deltas: string[] = [];
    const result = await streamTutor(3, 'Hi', (text) => deltas.push(text));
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
    await expect(streamTutor(3, 'Hi', vi.fn())).rejects.toMatchObject({ code: 'llm_unavailable' });
  });

  it('reports a stream cut before the reply as a network error', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(streamed(['event: delta\ndata: {"text":"a"}\n\n'])),
    );
    await expect(streamTutor(3, 'Hi', vi.fn())).rejects.toMatchObject({ code: 'network_error' });
  });
});
