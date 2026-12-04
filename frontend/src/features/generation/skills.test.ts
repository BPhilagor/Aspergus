import { describe, expect, it } from 'vitest';
import { parseSkills } from './skills';

describe('parseSkills', () => {
  it('splits on commas, semicolons and spaces, lower-cases and removes duplicates', () => {
    expect(parseSkills(' fractions.addition, Fractions.Addition;geometry.area  ')).toEqual([
      'fractions.addition',
      'geometry.area',
    ]);
  });

  it('returns no tag for an empty field', () => {
    expect(parseSkills('  ,  ')).toEqual([]);
  });
});
