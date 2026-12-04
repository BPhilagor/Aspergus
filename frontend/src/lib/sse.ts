/** One server-sent event: its name and raw data. */
export interface ServerEvent {
  event: string;
  data: string;
}

/** Events end with a blank line. */
const EVENT_SEPARATOR = /\r?\n\r?\n/;

/** Line break inside an event. */
const LINE_SEPARATOR = /\r?\n/;

/** Name of events without an `event:` field (SSE specification). */
const DEFAULT_EVENT = 'message';

/**
 * Extracts the complete events from received text; an incomplete trailing
 * event stays in `rest` until more text arrives.
 *
 * @param buffer - Text received and not parsed yet.
 * @returns The complete events, in order, and the unparsed rest.
 */
export function parseServerEvents(buffer: string): { events: ServerEvent[]; rest: string } {
  const blocks = buffer.split(EVENT_SEPARATOR);
  const rest = blocks.pop() ?? '';
  const events = blocks.map(parseBlock).filter((event): event is ServerEvent => event !== null);
  return { events, rest };
}

/**
 * Reads the `event:` and `data:` fields of one event block.
 *
 * @param block - Lines of one event.
 * @returns The event, with data lines joined by line breaks, or `null` when it
 *   has no data (comments, keep-alives), as the SSE specification says.
 */
function parseBlock(block: string): ServerEvent | null {
  let event = DEFAULT_EVENT;
  const data: string[] = [];
  for (const line of block.split(LINE_SEPARATOR)) {
    const colon = line.indexOf(':');
    if (colon <= 0) continue;
    const field = line.slice(0, colon);
    const value = line.slice(colon + 1).replace(/^ /, '');
    if (field === 'event') event = value;
    if (field === 'data') data.push(value);
  }
  return data.length ? { event, data: data.join('\n') } : null;
}
