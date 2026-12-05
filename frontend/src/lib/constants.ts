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

/** Application routes. Paths with `:params` have a builder below. */
export const ROUTES = {
  login: '/login',
  register: '/register',
  classes: '/classes',
  classDetail: '/classes/:classId',
  classDashboard: '/classes/:classId/dashboard',
  sessionDetail: '/sessions/:sessionId',
  sessionEditor: '/sessions/:sessionId/edit',
  sessionPlayer: '/sessions/:sessionId/play',
  review: '/reviews/:remediationId',
  documentReader: '/documents/:documentId',
} as const;

/** Builds the URL of a class page. @param classId - Class identifier. */
export const classPath = (classId: number): string => `/classes/${classId}`;

/** Builds the URL of a class dashboard. @param classId - Class identifier. */
export const classDashboardPath = (classId: number): string => `/classes/${classId}/dashboard`;

/** Builds the URL of a student's session page. @param sessionId - Session identifier. */
export const sessionPath = (sessionId: number): string => `/sessions/${sessionId}`;

/** Builds the URL of the session editor. @param sessionId - Session identifier. */
export const sessionEditorPath = (sessionId: number): string => `/sessions/${sessionId}/edit`;

/** Builds the URL of the exercise player. @param sessionId - Session identifier. */
export const sessionPlayerPath = (sessionId: number): string => `/sessions/${sessionId}/play`;

/** Builds the URL of a review page. @param remediationId - Review identifier. */
export const reviewPath = (remediationId: number): string => `/reviews/${remediationId}`;

/** Builds the URL of the document reader. @param documentId - Document identifier. */
export const documentPath = (documentId: number): string => `/documents/${documentId}`;

/** Longest answer the backend stores, mirrors `MAX_ANSWER_LENGTH`. */
export const MAX_ANSWER_LENGTH = 100;
