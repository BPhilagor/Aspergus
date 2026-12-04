import type { ExerciseTemplate, ExerciseType, Language } from '../../api/types';
import { parseAnswer } from '../../lib/numbers';

/** Option ids given to MCQ choices, in order (`McqOption.id` pattern). */
export const OPTION_IDS = ['a', 'b', 'c', 'd', 'e', 'f'] as const;

/** Choice count bounds, mirrors `MIN_MCQ_OPTIONS` and `MAX_MCQ_OPTIONS`. */
export const MIN_FORM_OPTIONS = 2;
export const MAX_FORM_OPTIONS = OPTION_IDS.length;

/** Default difficulty of a new exercise in the form. */
export const DEFAULT_FORM_DIFFICULTY = 2;

/** Line separator of the hints and accepted answers fields: one item per line. */
const LINE_SEPARATOR = /\r?\n/;

/** A choice of the MCQ form. */
export interface DraftOption {
  text: string;
  misconception: string;
}

/** State of the simple exercise form (SES-02). */
export interface ExerciseDraft {
  type: ExerciseType;
  skill: string;
  difficulty: number;
  prompt: string;
  answer: string;
  tolerance: string;
  unit: string;
  options: DraftOption[];
  correctIndex: number;
  /** Accepted short-text answers, one per line. */
  accepted: string;
  caseSensitive: boolean;
  hints: string;
  explanation: string;
}

/** Problems found before sending the draft; keys of `editor.form.errors`. */
export type DraftError =
  'answer_not_number' | 'tolerance_not_number' | 'empty_option' | 'no_accepted';

/**
 * Returns an empty draft.
 *
 * @returns A numeric draft with two empty choices ready for the MCQ mode.
 */
export function emptyDraft(): ExerciseDraft {
  return {
    type: 'numeric',
    skill: '',
    difficulty: DEFAULT_FORM_DIFFICULTY,
    prompt: '',
    answer: '',
    tolerance: '',
    unit: '',
    options: Array.from({ length: MIN_FORM_OPTIONS }, () => ({ text: '', misconception: '' })),
    correctIndex: 0,
    accepted: '',
    caseSensitive: false,
    hints: '',
    explanation: '',
  };
}

/**
 * Finds the problems the backend could not explain in form terms.
 *
 * @param draft - Form state.
 * @returns The problems; empty when the draft can be sent.
 */
export function draftErrors(draft: ExerciseDraft): DraftError[] {
  const errors: DraftError[] = [];
  if (draft.type === 'numeric') {
    if (parseAnswer(draft.answer) === null) errors.push('answer_not_number');
    if (draft.tolerance.trim() !== '' && parseAnswer(draft.tolerance) === null) {
      errors.push('tolerance_not_number');
    }
  } else if (draft.type === 'short_text') {
    if (lines(draft.accepted).length === 0) errors.push('no_accepted');
  } else if (draft.options.some((option) => option.text.trim() === '')) {
    errors.push('empty_option');
  }
  return errors;
}

/**
 * Converts a valid draft into a fixed exercise template (no random parameters);
 * the backend validates it (see `docs/exercise-format.md`).
 *
 * @param draft - Form state without `draftErrors`.
 * @param language - Session language.
 * @returns The raw template.
 */
export function buildTemplate(draft: ExerciseDraft, language: Language): Record<string, unknown> {
  const common = {
    skill: draft.skill.trim().toLowerCase(),
    difficulty: draft.difficulty,
    language,
    prompt: draft.prompt.trim(),
    hints: lines(draft.hints),
    explanation: draft.explanation.trim(),
  };
  if (draft.type === 'numeric') {
    return {
      type: 'numeric',
      ...common,
      solution: {
        expr: String(parseAnswer(draft.answer)),
        tolerance: parseAnswer(draft.tolerance) ?? 0,
      },
      ...(draft.unit.trim() ? { unit: draft.unit.trim() } : {}),
    };
  }
  if (draft.type === 'short_text') {
    return {
      type: 'short_text',
      ...common,
      accepted: lines(draft.accepted),
      case_sensitive: draft.caseSensitive,
    };
  }
  return { type: 'mcq', ...common, options: draft.options.map(toOption(draft.correctIndex)) };
}

/**
 * Splits a multi-line field into its non-empty, trimmed lines.
 *
 * @param text - Field value.
 * @returns The lines.
 */
function lines(text: string): string[] {
  return text
    .split(LINE_SEPARATOR)
    .map((line) => line.trim())
    .filter((line) => line !== '');
}

/**
 * Builds the template option mapper for a given correct choice.
 *
 * @param correctIndex - Index of the correct choice.
 * @returns A mapper from draft option to template option.
 */
function toOption(correctIndex: number) {
  return (option: DraftOption, index: number) => {
    const misconception = option.misconception.trim().toLowerCase();
    const correct = index === correctIndex;
    return {
      id: OPTION_IDS[index],
      text: option.text.trim(),
      correct,
      ...(!correct && misconception ? { misconception } : {}),
    };
  };
}

/**
 * Tells whether a template draws random values (it has at least one parameter).
 *
 * @param template - Exercise template.
 * @returns `true` if each instance can show different values.
 */
export function isParametric(template: ExerciseTemplate): boolean {
  const { params } = template;
  return typeof params === 'object' && params !== null && Object.keys(params).length > 0;
}
