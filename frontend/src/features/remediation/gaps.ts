import type { SkillStat } from '../../api/types';

/**
 * Skills of a session the student may review: those not mastered yet.
 *
 * @param skills - The student's results in the session.
 * @returns Their tags, in the given order.
 */
export function gapSkills(skills: SkillStat[]): string[] {
  return skills.filter((skill) => skill.level !== 'mastered').map((skill) => skill.skill);
}
