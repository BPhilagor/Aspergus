/** A numeric interval. */
export interface Range {
  min: number;
  max: number;
}

/**
 * Maps a value of one interval to another (for example, data to pixels).
 *
 * @param value - Value in `from`.
 * @param from - Source interval.
 * @param to - Target interval.
 * @returns The mapped value.
 */
export function scale(value: number, from: Range, to: Range): number {
  return to.min + ((value - from.min) / (from.max - from.min)) * (to.max - to.min);
}

/**
 * Rounds a value to the nearest step from a start, then clamps it to a range.
 *
 * @param value - Raw value.
 * @param range - Allowed interval; also the start of the steps.
 * @param step - Step size (> 0).
 * @returns The snapped value.
 */
export function snap(value: number, range: Range, step: number): number {
  const snapped = range.min + Math.round((value - range.min) / step) * step;
  return Math.min(range.max, Math.max(range.min, snapped));
}

/**
 * Evaluates a polynomial with Horner's method.
 *
 * @param coefficients - Highest degree first, for example `[1, 0, -4]` for x² − 4.
 * @param x - Point.
 * @returns The value of the polynomial at `x`.
 */
export function polynomial(coefficients: number[], x: number): number {
  return coefficients.reduce((total, coefficient) => total * x + coefficient, 0);
}

/**
 * Reads the bound variables of a widget from the drawn values.
 *
 * @param bind - Variable names, in widget order.
 * @param values - Values sent with the exercise.
 * @returns The numbers, or `null` if one is missing.
 */
export function boundValues(bind: string[], values: Record<string, number>): number[] | null {
  const numbers = bind.map((name) => values[name]);
  return numbers.every((n): n is number => typeof n === 'number' && Number.isFinite(n))
    ? numbers
    : null;
}

/** A fraction drawn as a bar. */
export interface Fraction {
  numerator: number;
  denominator: number;
}

/**
 * Splits bound numbers into numerator/denominator pairs, dropping invalid ones.
 *
 * @param numbers - Bound values, by pairs.
 * @returns The fractions with a positive integer denominator.
 */
export function toFractions(numbers: number[]): Fraction[] {
  const fractions: Fraction[] = [];
  for (let i = 0; i + 1 < numbers.length; i += 2) {
    const [numerator, denominator] = [numbers[i] ?? 0, numbers[i + 1] ?? 0];
    if (Number.isInteger(denominator) && denominator > 0 && numerator >= 0) {
      fractions.push({ numerator, denominator });
    }
  }
  return fractions;
}

/**
 * Writes a polynomial for screen readers, for example `2x^2 + 1`.
 *
 * @param coefficients - Highest degree first.
 * @returns A readable expression.
 */
export function describePolynomial(coefficients: number[]): string {
  const degree = coefficients.length - 1;
  const terms = coefficients
    .map((c, i) => ({ c, power: degree - i }))
    .filter(({ c }) => c !== 0)
    .map(({ c, power }) => (power === 0 ? `${c}` : `${c}x${power > 1 ? `^${power}` : ''}`));
  return terms.length ? terms.join(' + ').replaceAll('+ -', '- ') : '0';
}
