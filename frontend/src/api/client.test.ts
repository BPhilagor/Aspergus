import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError, apiRequest, isErrorBody } from './client';

function mockFetch(response: Response | Error) {
  const fn = vi.fn(() =>
    response instanceof Error ? Promise.reject(response) : Promise.resolve(response),
  );
  vi.stubGlobal('fetch', fn);
  return fn;
}

afterEach(() => vi.unstubAllGlobals());

describe('isErrorBody', () => {
  it('accepts the backend error shape and rejects anything else', () => {
    expect(isErrorBody({ code: 'x', message: 'y', details: [] })).toBe(true);
    expect(isErrorBody({ detail: 'x' })).toBe(false);
    expect(isErrorBody(null)).toBe(false);
  });
});

describe('apiRequest', () => {
  it('sends JSON under the API prefix and returns the decoded body', async () => {
    const fetchMock = mockFetch(Response.json({ id: 1 }));
    await expect(apiRequest('/me', { method: 'POST', body: { a: 1 } })).resolves.toEqual({ id: 1 });
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/me',
      expect.objectContaining({ method: 'POST', body: '{"a":1}' }),
    );
  });

  it('returns undefined for 204 responses', async () => {
    mockFetch(new Response(null, { status: 204 }));
    await expect(apiRequest('/auth/logout', { method: 'POST' })).resolves.toBeUndefined();
  });

  it('throws an ApiError carrying the backend code', async () => {
    mockFetch(
      Response.json({ code: 'invalid_credentials', message: 'no', details: [] }, { status: 401 }),
    );
    const error = await apiRequest('/auth/login').catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 401, code: 'invalid_credentials' });
  });

  it('maps network failures to the network_error code', async () => {
    mockFetch(new TypeError('offline'));
    await expect(apiRequest('/me')).rejects.toMatchObject({ status: 0, code: 'network_error' });
  });
});
