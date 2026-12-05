import { apiRequest } from './client';
import type { Language, LoginPayload, RegisterPayload, User } from './types';

/**
 * Creates an account and opens a session.
 *
 * @param payload - Registration data.
 * @returns The created user.
 * @throws {ApiError} When the email is taken or the data is invalid.
 */
export function register(payload: RegisterPayload): Promise<User> {
  return apiRequest<User>('/auth/register', { method: 'POST', body: payload });
}

/**
 * Logs in with email and password.
 *
 * @param payload - Credentials.
 * @returns The authenticated user.
 * @throws {ApiError} When the credentials are wrong.
 */
export function login(payload: LoginPayload): Promise<User> {
  return apiRequest<User>('/auth/login', { method: 'POST', body: payload });
}

/**
 * Closes the current session.
 *
 * @throws {ApiError} When the request fails.
 */
export async function logout(): Promise<void> {
  await apiRequest<unknown>('/auth/logout', { method: 'POST' });
}

/**
 * Fetches the current user.
 *
 * @returns The authenticated user.
 * @throws {ApiError} With status 401 when nobody is logged in.
 */
export function fetchMe(): Promise<User> {
  return apiRequest<User>('/me');
}

/**
 * Stores the current user's preferred language, which the UI, the model replies
 * and the translated courses follow.
 *
 * @param language - New preferred language.
 * @returns The updated user.
 * @throws {ApiError} With status 401 when nobody is logged in.
 */
export function updateLanguage(language: Language): Promise<User> {
  return apiRequest<User>('/me', { method: 'PATCH', body: { language } });
}
