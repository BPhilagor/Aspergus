import { describe, expect, it } from 'vitest';
import { formatAnswer, parseAnswer } from './numbers';

describe('parseAnswer', () => {
  it.each([
    ['0.75', 0.75],
    ['0,75', 0.75],
    ['3/4', 0.75],
    ["1'000", 1000],
    ['-2', -2],
    [' 5 ', 5],
  ])('reads %s', (text, expected) => {
    expect(parseAnswer(text)).toBe(expected);
  });

  it.each(['', 'abc', '1/0', '1.2.3'])('rejects %s', (text) => {
    expect(parseAnswer(text)).toBeNull();
  });
});

describe('formatAnswer', () => {
  it('uses the decimal separator of the language and trims decimals', () => {
    expect(formatAnswer(0.75, 'fr')).toBe('0,75');
    expect(formatAnswer(0.75, 'en')).toBe('0.75');
    expect(formatAnswer(1 / 3, 'en')).toBe('0.3333');
    expect(formatAnswer(2, 'de')).toBe('2');
  });
});
