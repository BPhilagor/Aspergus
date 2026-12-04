import { SKILL_SEPARATOR } from './constants';

/**
 * Splits the skill field into tags: lower-cased, de-duplicated, empty parts dropped.
 * The backend validates the tag syntax.
 *
 * @param text - Raw field value, for example `"fractions.addition, Fractions.comparison"`.
 * @returns The tags, in input order.
 */
export function parseSkills(text: string): string[] {
  const tags = text
    .split(SKILL_SEPARATOR)
    .map((tag) => tag.trim().toLowerCase())
    .filter((tag) => tag !== '');
  return [...new Set(tags)];
}
