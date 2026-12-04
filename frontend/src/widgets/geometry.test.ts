import { describe, expect, it } from 'vitest';
import { boundValues, polynomial, scale, snap } from './geometry';

describe('widget geometry', () => {
  it('maps between intervals', () => {
    expect(scale(5, { min: 0, max: 10 }, { min: 0, max: 200 })).toBe(100);
    expect(scale(0, { min: -1, max: 1 }, { min: 100, max: 0 })).toBe(50);
  });

  it('snaps to steps inside the range', () => {
    expect(snap(0.37, { min: 0, max: 1 }, 0.25)).toBe(0.25);
    expect(snap(7, { min: 0, max: 5 }, 1)).toBe(5);
    expect(snap(-3, { min: -2, max: 2 }, 0.5)).toBe(-2);
  });

  it('evaluates polynomials, highest degree first', () => {
    expect(polynomial([1, 0, -4], 3)).toBe(5);
    expect(polynomial([2, 1], -1)).toBe(-1);
    expect(polynomial([7], 100)).toBe(7);
  });

  it('reads bound values or reports a missing one', () => {
    expect(boundValues(['a', 'b'], { a: 1, b: 2, c: 3 })).toEqual([1, 2]);
    expect(boundValues(['a', 'z'], { a: 1 })).toBeNull();
  });
});
