import { describe, expect, it } from 'vitest';
import { isNearBottom } from './useStickToBottom';

describe('isNearBottom', () => {
  it('is true at the end and within the threshold', () => {
    expect(isNearBottom({ scrollHeight: 500, clientHeight: 200, scrollTop: 300 })).toBe(true);
    expect(isNearBottom({ scrollHeight: 500, clientHeight: 200, scrollTop: 260 })).toBe(true);
  });

  it('is false when the user scrolled up', () => {
    expect(isNearBottom({ scrollHeight: 500, clientHeight: 200, scrollTop: 100 })).toBe(false);
  });
});
