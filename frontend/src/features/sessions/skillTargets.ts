import type { SkillTarget } from '../../api/types';

/** Smallest number of attempts a skill can require, mirrors `MIN_REQUIRED_ATTEMPTS`. */
export const MIN_REQUIRED_ATTEMPTS = 1;

/** Largest number of attempts a skill can require, mirrors `MAX_REQUIRED_ATTEMPTS`. */
export const MAX_REQUIRED_ATTEMPTS = 30;

/**
 * The values a teacher changed, ready to send.
 *
 * @param targets - Current values from the server.
 * @param draft - Values typed in the form, per skill.
 * @returns The changed skills with their new value.
 */
export function changedTargets(
  targets: SkillTarget[],
  draft: Record<string, number>,
): { skill: string; required: number }[] {
  return targets
    .filter(
      (target) => draft[target.skill] !== undefined && draft[target.skill] !== target.required,
    )
    .map((target) => ({ skill: target.skill, required: draft[target.skill] ?? target.required }));
}
