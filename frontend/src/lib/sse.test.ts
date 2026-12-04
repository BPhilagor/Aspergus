import { describe, expect, it } from 'vitest';
import { parseServerEvents } from './sse';

describe('parseServerEvents', () => {
  it('returns complete events and keeps the incomplete tail', () => {
    const { events, rest } = parseServerEvents(
      'event: delta\ndata: {"text":"Bon"}\n\nevent: delta\ndata: {"te',
    );
    expect(events).toEqual([{ event: 'delta', data: '{"text":"Bon"}' }]);
    expect(rest).toBe('event: delta\ndata: {"te');
  });

  it('handles CRLF, comments, default names and multi-line data', () => {
    const { events, rest } = parseServerEvents(': ping\r\n\r\ndata: a\r\ndata: b\r\n\r\n');
    expect(events).toEqual([{ event: 'message', data: 'a\nb' }]);
    expect(rest).toBe('');
  });
});
