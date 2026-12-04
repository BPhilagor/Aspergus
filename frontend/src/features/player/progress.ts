/**
 * Fraction of a session already answered, for the progress bar (SOLVE-05).
 *
 * @param answered - Number of answered exercises.
 * @param total - Number of exercises in the session.
 * @returns A ratio clamped to `[0, 1]`; `0` for an empty session.
 */
export function progressRatio(answered: number, total: number): number {
  if (total <= 0) return 0;
  return Math.min(Math.max(answered / total, 0), 1);
}
