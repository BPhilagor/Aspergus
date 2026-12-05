/**
 * A small Markdown subset for model replies (AST-01): paragraphs, line breaks,
 * bullet and numbered lists, headings, **bold**, *italic* and `code`. It builds a
 * tree rendered by React, never HTML, so a reply cannot inject markup.
 */

/** Inline piece of text. */
export type Inline =
  | { kind: 'text'; text: string }
  | { kind: 'strong'; children: Inline[] }
  | { kind: 'em'; children: Inline[] }
  | { kind: 'code'; text: string };

/** Block of text. */
export type Block =
  | { kind: 'paragraph'; lines: Inline[][] }
  | { kind: 'heading'; content: Inline[] }
  | { kind: 'list'; ordered: boolean; items: Inline[][] };

/**
 * Inline markers, in priority order: code, bold (`**` or `__`), italic (`*` or `_`).
 * Markers must hug the text (`** x**` stays literal); an unclosed marker, for
 * example while a reply is streaming, stays as typed.
 */
const INLINE_PATTERN =
  /`([^`\n]+)`|\*\*(?=\S)(.+?)(?<=\S)\*\*|__(?=\S)(.+?)(?<=\S)__|\*(?=[^\s*])([^*\n]+?)(?<=[^\s*])\*|(?<![\p{L}\p{N}])_(?=\S)([^_\n]+?)(?<=\S)_(?![\p{L}\p{N}])/gu;
const BULLET = /^\s*[-*•]\s+(.*)$/;
const NUMBERED = /^\s*\d+[.)]\s+(.*)$/;
const HEADING = /^\s*#{1,6}\s+(.*)$/;

/**
 * Parses the inline markers of one line.
 *
 * @param text - Line of text.
 * @returns Text, bold, italic and code pieces.
 */
export function parseInline(text: string): Inline[] {
  const result: Inline[] = [];
  let last = 0;
  for (const match of text.matchAll(INLINE_PATTERN)) {
    if (match.index > last) result.push({ kind: 'text', text: text.slice(last, match.index) });
    const [, code, bold, boldAlt, italic, italicAlt] = match;
    if (code !== undefined) result.push({ kind: 'code', text: code });
    else if (bold !== undefined || boldAlt !== undefined)
      result.push({ kind: 'strong', children: parseInline(bold ?? boldAlt ?? '') });
    else result.push({ kind: 'em', children: parseInline(italic ?? italicAlt ?? '') });
    last = match.index + match[0].length;
  }
  if (last < text.length) result.push({ kind: 'text', text: text.slice(last) });
  return result;
}

/** Kind of a source line. */
function lineKind(line: string): 'blank' | 'bullet' | 'numbered' | 'heading' | 'text' {
  if (line.trim() === '') return 'blank';
  if (HEADING.test(line)) return 'heading';
  if (BULLET.test(line)) return 'bullet';
  if (NUMBERED.test(line)) return 'numbered';
  return 'text';
}

/**
 * Parses a reply into blocks: consecutive text lines form a paragraph (with line
 * breaks), consecutive list lines a list, `#` lines a heading.
 *
 * @param text - Reply text.
 * @returns The blocks, in order.
 */
export function parseBlocks(text: string): Block[] {
  const blocks: Block[] = [];
  for (const line of text.split(/\r?\n/)) {
    const kind = lineKind(line);
    const previous = blocks.at(-1);
    if (kind === 'blank') {
      blocks.push({ kind: 'paragraph', lines: [] });
    } else if (kind === 'heading') {
      blocks.push({ kind: 'heading', content: parseInline(HEADING.exec(line)?.[1] ?? '') });
    } else if (kind === 'text') {
      if (previous?.kind === 'paragraph') previous.lines.push(parseInline(line.trim()));
      else blocks.push({ kind: 'paragraph', lines: [parseInline(line.trim())] });
    } else {
      const ordered = kind === 'numbered';
      const item = parseInline(((ordered ? NUMBERED : BULLET).exec(line)?.[1] ?? '').trim());
      if (previous?.kind === 'list' && previous.ordered === ordered) previous.items.push(item);
      else blocks.push({ kind: 'list', ordered, items: [item] });
    }
  }
  return blocks.filter((block) => block.kind !== 'paragraph' || block.lines.length > 0);
}
