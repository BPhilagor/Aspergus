import { API_BASE_URL, HTTP_NO_CONTENT, NETWORK_ERROR_CODE } from '../lib/constants';
import type { ErrorBody, FieldError } from './types';

/** Error thrown for any failed API call, carrying the backend error code. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: FieldError[];

  /**
   * @param status - HTTP status, or `0` when the server could not be reached.
   * @param body - Parsed error body.
   */
  constructor(status: number, body: ErrorBody) {
    super(body.message);
    this.name = 'ApiError';
    this.status = status;
    this.code = body.code;
    this.details = body.details;
  }
}

/**
 * Narrows an unknown JSON value to the backend error body.
 *
 * @param value - Decoded JSON.
 * @returns `true` if the value has the `ErrorBody` shape.
 */
export function isErrorBody(value: unknown): value is ErrorBody {
  if (typeof value !== 'object' || value === null) return false;
  const candidate = value as Record<string, unknown>;
  return typeof candidate.code === 'string' && typeof candidate.message === 'string';
}

/**
 * Builds an `ApiError` from a failed response.
 *
 * @param response - Response with a non-2xx status.
 * @returns The error to throw.
 */
async function toApiError(response: Response): Promise<ApiError> {
  const body: unknown = await response.json().catch(() => null);
  if (isErrorBody(body)) {
    return new ApiError(response.status, { ...body, details: body.details ?? [] });
  }
  return new ApiError(response.status, {
    code: NETWORK_ERROR_CODE,
    message: response.statusText,
    details: [],
  });
}

/**
 * Sends a JSON request to the backend with the session cookie.
 *
 * @param path - Route relative to `API_BASE_URL`, for example `/me`.
 * @param init - Method and optional JSON body.
 * @returns The decoded response body (`undefined` for 204 responses).
 * @throws {ApiError} When the request fails or the server returns an error.
 */
export async function apiRequest<T>(
  path: string,
  init: { method?: string; body?: unknown } = {},
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method: init.method ?? 'GET',
      credentials: 'same-origin',
      headers: init.body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: init.body === undefined ? undefined : JSON.stringify(init.body),
    });
  } catch {
    throw new ApiError(0, { code: NETWORK_ERROR_CODE, message: 'Network error', details: [] });
  }
  if (!response.ok) throw await toApiError(response);
  if (response.status === HTTP_NO_CONTENT) return undefined as T;
  return (await response.json()) as T;
}
