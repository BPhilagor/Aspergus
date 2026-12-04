import { describe, expect, it } from 'vitest';
import { progressRatio } from './progress';

describe('progressRatio', () => {
  it('returns the answered fraction', () => {
    expect(progressRatio(1, 4)).toBe(0.25);
  });

  it('handles empty sessions and clamps out-of-range values', () => {
    expect(progressRatio(0, 0)).toBe(0);
    expect(progressRatio(5, 4)).toBe(1);
    expect(progressRatio(-1, 4)).toBe(0);
  });
});
