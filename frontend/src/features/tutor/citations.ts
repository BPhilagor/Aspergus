/** Matches a citation label such as `doc:3#2`. */
const CITATION_LABEL = /^doc:(\d+)#(\d+)$/;

/** Matches citation markers inside a tutor reply, e.g. `[doc:3#2]`. */
export const CITATION_MARKER = /\[(doc:\d+#\d+)\]/g;

/** A parsed citation label. */
export interface CitationRef {
  documentId: number;
  index: number;
}

/**
 * Parses a citation label produced by the tutor.
 *
 * @param label - Label such as `doc:3#2`.
 * @returns The document id and chunk index, or `null` when malformed.
 */
export function parseCitation(label: string): CitationRef | null {
  const match = CITATION_LABEL.exec(label);
  if (!match?.[1] || !match[2]) return null;
  return { documentId: Number(match[1]), index: Number(match[2]) };
}

/**
 * Removes citation markers from a reply; citations are shown separately.
 *
 * @param text - Tutor reply.
 * @returns The text without `[doc:x#y]` markers.
 */
export function stripCitationMarkers(text: string): string {
  return text
    .replace(CITATION_MARKER, '')
    .replace(/ {2,}/g, ' ')
    .replace(/ ([.,;:!?])/g, '$1')
    .trim();
}
