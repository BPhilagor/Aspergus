import type { MasteryLevel, SkillStat, StudentStats } from '../../api/types';

/** Multiplier from a 0–1 ratio to a percentage. */
const PERCENT = 100;

/** Tailwind classes of each mastery band, also used for the legend. */
export const LEVEL_CLASSES: Record<MasteryLevel, string> = {
  weak: 'bg-red-100 text-red-900',
  developing: 'bg-amber-100 text-amber-900',
  mastered: 'bg-green-100 text-green-900',
};

/** Bar colors of each mastery band. */
export const LEVEL_BAR_CLASSES: Record<MasteryLevel, string> = {
  weak: 'bg-red-500',
  developing: 'bg-amber-500',
  mastered: 'bg-green-600',
};

/** Classes of a heatmap cell without any attempt. */
export const EMPTY_CELL_CLASSES = 'bg-slate-50 text-slate-400';

/** Display order of the bands in legends. */
export const LEVELS: readonly MasteryLevel[] = ['weak', 'developing', 'mastered'];

/**
 * Converts a 0–1 ratio to a rounded percentage.
 *
 * @param ratio - Value between 0 and 1.
 * @returns The percentage, for example `75` for `0.749`.
 */
export function toPercent(ratio: number): number {
  return Math.round(ratio * PERCENT);
}

/**
 * Finds a student's result on a skill, for one heatmap cell.
 *
 * @param student - Row of the heatmap.
 * @param skill - Column skill tag.
 * @returns The result, or `undefined` if the student has no attempt on it.
 */
export function cellFor(student: StudentStats, skill: string): SkillStat | undefined {
  return student.skills.find((stat) => stat.skill === skill);
}

/** Kind of result of one attempt, for the score history bars. */
export type AttemptOutcome = 'correct' | 'helped' | 'wrong';

/** Bar color of each attempt outcome. */
export const OUTCOME_BAR_CLASSES: Record<AttemptOutcome, string> = {
  correct: 'bg-green-600',
  helped: 'bg-amber-500',
  wrong: 'bg-red-500',
};

/** Bar color of an attempt still missing to reach the number required (D-59). */
export const MISSING_BAR_CLASSES = 'bg-slate-300';

/**
 * Classifies one attempt score.
 *
 * @param score - Attempt score between 0 and 1 (1: correct without hint).
 * @returns `wrong` for 0, `correct` for 1, `helped` in between (correct with hints).
 */
export function outcomeOf(score: number): AttemptOutcome {
  if (score <= 0) return 'wrong';
  return score >= 1 ? 'correct' : 'helped';
}
