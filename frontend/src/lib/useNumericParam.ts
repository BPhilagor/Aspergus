import { useParams } from 'react-router';

/**
 * Reads a numeric route parameter such as `:classId`.
 *
 * @param name - Parameter name.
 * @returns The parsed integer.
 * @throws {Error} When the parameter is missing or not an integer.
 */
export function useNumericParam(name: string): number {
  const raw = useParams()[name];
  const value = Number(raw);
  if (!Number.isInteger(value)) throw new Error(`Invalid route parameter ${name}`);
  return value;
}
