import type { Language } from '../api/types';

/** Characters ignored in typed answers, mirrors `IGNORED_ANSWER_CHARACTERS`. */
const IGNORED_CHARACTERS = /[ '\u2019\u00a0]/g;

/** A plain number with an optional sign and a dot or comma decimal part. */
const DECIMAL = /^[+-]?\d+(?:[.,]\d+)?$/;

/** A simple fraction such as `-3/4`. */
const FRACTION = /^([+-]?\d+)\/(\d+)$/;

/** Languages written with a decimal comma, mirrors the backend formatting. */
const COMMA_LANGUAGES: ReadonlySet<Language> = new Set<Language>(['fr', 'de', 'it']);

/** Decimals kept when a widget writes an answer. */
const ANSWER_DECIMALS = 4;

/**
 * Parses a typed numeric answer like the backend does: `0.75`, `0,75`, `3/4`, `1'000`.
 *
 * @param text - Typed answer.
 * @returns The number, or `null` when the text is not a number.
 */
export function parseAnswer(text: string): number | null {
  const cleaned = text.replace(IGNORED_CHARACTERS, '');
  const fraction = FRACTION.exec(cleaned);
  if (fraction?.[1] && fraction[2]) {
    const denominator = Number(fraction[2]);
    return denominator === 0 ? null : Number(fraction[1]) / denominator;
  }
  return DECIMAL.test(cleaned) ? Number(cleaned.replace(',', '.')) : null;
}

/**
 * Formats a number for an answer field, with the decimal separator of the language.
 *
 * @param value - Number to write.
 * @param language - Exercise language.
 * @returns For example `0,75` in French, `0.75` in English.
 */
export function formatAnswer(value: number, language: Language): string {
  const text = String(Number(value.toFixed(ANSWER_DECIMALS)));
  return COMMA_LANGUAGES.has(language) ? text.replace('.', ',') : text;
}
