import { describe, expect, it } from 'vitest';
import { ApiError } from '../api/client';
import { errorMessageKey } from './errors';

describe('errorMessageKey', () => {
  it('maps known backend codes to their translation key', () => {
    const error = new ApiError(409, { code: 'email_taken', message: '', details: [] });
    expect(errorMessageKey(error)).toBe('errors.email_taken');
  });

  it('falls back to the generic message', () => {
    expect(errorMessageKey(new ApiError(500, { code: 'boom', message: '', details: [] }))).toBe(
      'errors.generic',
    );
    expect(errorMessageKey(new Error('x'))).toBe('errors.generic');
  });
});
