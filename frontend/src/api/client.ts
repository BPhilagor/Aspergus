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
export async function toApiError(response: Response): Promise<ApiError> {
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
 * Encodes a request body: `FormData` is sent as multipart, anything else as JSON.
 *
 * @param body - Request body, or `undefined` for none.
 * @returns The `headers` and `body` fields of the fetch options.
 */
export function encodeBody(body: unknown): Pick<RequestInit, 'headers' | 'body'> {
  if (body === undefined) return {};
  if (body instanceof FormData) return { body };
  return { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) };
}

/**
 * Sends a request to the backend with the session cookie.
 *
 * @param path - Route relative to `API_BASE_URL`, for example `/me`.
 * @param init - Method and optional body (JSON value or `FormData`).
 * @returns The decoded response body (`undefined` for 204 responses).
 * @throws {ApiError} When the request fails or the server returns an error.
 */
export async function apiRequest<T>(
  path: string,
  init: { method?: string; body?: unknown } = {},
): Promise<T> {
  const response = await apiFetch(path, init);
  if (response.status === HTTP_NO_CONTENT) return undefined as T;
  return (await response.json()) as T;
}

/**
 * Sends a request and returns the successful response without reading it,
 * for streamed bodies.
 *
 * @param path - Route relative to `API_BASE_URL`.
 * @param init - Method and optional body (JSON value or `FormData`).
 * @returns The response, with a 2xx status.
 * @throws {ApiError} When the request fails or the server returns an error.
 */
export async function apiFetch(
  path: string,
  init: { method?: string; body?: unknown } = {},
): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method: init.method ?? 'GET',
      credentials: 'same-origin',
      ...encodeBody(init.body),
    });
  } catch {
    throw networkError();
  }
  if (!response.ok) throw await toApiError(response);
  return response;
}

/**
 * Error used when the server cannot be reached or a stream is cut.
 *
 * @returns An `ApiError` with status `0` and `NETWORK_ERROR_CODE`.
 */
export function networkError(): ApiError {
  return new ApiError(0, { code: NETWORK_ERROR_CODE, message: 'Network error', details: [] });
}
