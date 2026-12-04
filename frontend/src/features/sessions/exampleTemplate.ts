import type { Language } from '../../api/types';

/** Indentation used when pretty-printing JSON templates in the editor. */
export const JSON_INDENT = 2;

/**
 * Returns an example numeric template, pre-filled in the editor so teachers
 * see the format (see `docs/exercise-format.md`).
 *
 * @param language - Language of the session.
 * @returns A valid template object.
 */
export function exampleTemplate(language: Language): Record<string, unknown> {
  return {
    type: 'numeric',
    skill: 'fractions.addition',
    difficulty: 2,
    language,
    prompt: '{a}/{b} + {c}/{b} = ?',
    params: {
      a: { kind: 'int', min: 1, max: 5 },
      b: { kind: 'int', min: 2, max: 9 },
      c: { kind: 'int', min: 1, max: 5 },
    },
    solution: { expr: 'a/b + c/b', tolerance: 0.01 },
    hints: ['{a} + {c} = ?'],
    explanation: '({a} + {c}) / {b}',
    widget: { kind: 'fraction_bars', bind: ['a', 'b', 'c', 'b'] },
  };
}
