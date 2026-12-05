import { ApiError } from '../api/client';

/** Backend error codes that have a dedicated translation under `errors.*`. */
export const TRANSLATED_ERROR_CODES = [
  'invalid_credentials',
  'email_taken',
  'not_authenticated',
  'forbidden',
  'not_found',
  'already_member',
  'invalid_join_code',
  'validation_error',
  'network_error',
  'invalid_template',
  'llm_unavailable',
  'llm_invalid_output',
  'nothing_to_review',
  'no_practice_exercise',
  'skill_not_reviewable',
] as const;

/**
 * Maps any thrown value to the i18n key of a user-facing message.
 *
 * @param error - Value caught from an API call.
 * @returns A key under `errors.*`, falling back to `errors.generic`.
 */
export function errorMessageKey(error: unknown): string {
  if (error instanceof ApiError) {
    const known = TRANSLATED_ERROR_CODES.find((code) => code === error.code);
    if (known) return `errors.${known}`;
  }
  return 'errors.generic';
}
