import { describe, expect, it } from 'vitest';
import type { StudentStats } from '../../api/types';
import { cellFor, toPercent } from './mastery';

describe('mastery helpers', () => {
  it('rounds ratios to percentages', () => {
    expect(toPercent(0.749)).toBe(75);
    expect(toPercent(0)).toBe(0);
  });

  it('finds the cell of a skill, or nothing', () => {
    const student: StudentStats = {
      student_id: 1,
      display_name: 'Léa',
      answered: 1,
      skills: [
        {
          skill: 'a',
          attempts: 1,
          correct: 1,
          success_rate: 1,
          mastery: 1,
          level: 'mastered',
          required: 1,
          history: [1],
        },
      ],
    };
    expect(cellFor(student, 'a')?.mastery).toBe(1);
    expect(cellFor(student, 'b')).toBeUndefined();
  });
});
