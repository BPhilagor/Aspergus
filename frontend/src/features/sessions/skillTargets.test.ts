import { describe, expect, it } from 'vitest';
import type { SkillTarget } from '../../api/types';
import { changedTargets } from './skillTargets';

const TARGETS: SkillTarget[] = [
  { skill: 'a', exercise_count: 2, required: 2, default_required: 2 },
  { skill: 'b', exercise_count: 1, required: 4, default_required: 1 },
];

describe('changedTargets', () => {
  it('keeps only the values that differ from the server', () => {
    expect(changedTargets(TARGETS, {})).toEqual([]);
    expect(changedTargets(TARGETS, { a: 2, b: 3 })).toEqual([{ skill: 'b', required: 3 }]);
  });
});
