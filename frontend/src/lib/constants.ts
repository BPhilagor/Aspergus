/** Prefix of every backend route, proxied by Vite in dev and nginx in production. */
export const API_BASE_URL = '/api';

/** Error code used when the server cannot be reached or answers with garbage. */
export const NETWORK_ERROR_CODE = 'network_error';

/** HTTP status returned by endpoints that have no response body. */
export const HTTP_NO_CONTENT = 204;

/** Minimum password length, mirrors `MIN_PASSWORD_LENGTH` in the backend. */
export const MIN_PASSWORD_LENGTH = 8;

/** Length of a class join code, mirrors `JOIN_CODE_LENGTH` in the backend. */
export const JOIN_CODE_LENGTH = 6;

/** Application routes. */
export const ROUTES = {
  login: '/login',
  register: '/register',
  classes: '/classes',
} as const;
