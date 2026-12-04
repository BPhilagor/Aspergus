/**
 * Types mirroring the backend schemas (`backend/app/schemas`).
 * Keep them in sync with `docs/api.md`.
 */

/** Role of a user account. */
export type UserRole = 'teacher' | 'student';

/** Languages supported by the UI and the exercises. */
export const LANGUAGES = ['fr', 'de', 'it', 'en'] as const;

/** One of the supported languages. */
export type Language = (typeof LANGUAGES)[number];

/** Public view of a user (`UserOut`). */
export interface User {
  id: number;
  email: string;
  display_name: string;
  role: UserRole;
  language: Language;
}

/** Payload of `POST /api/auth/register`. */
export interface RegisterPayload {
  email: string;
  password: string;
  display_name: string;
  role: UserRole;
  language: Language;
}

/** Payload of `POST /api/auth/login`. */
export interface LoginPayload {
  email: string;
  password: string;
}

/** A class (`ClassOut`). The join code is only present for its teacher. */
export interface Classroom {
  id: number;
  name: string;
  teacher_id: number;
  join_code: string | null;
}

/** A student listed to the teacher of a class (`StudentOut`). */
export interface Student {
  id: number;
  display_name: string;
}

/** One field-level validation problem. */
export interface FieldError {
  loc: (string | number)[];
  message: string;
}

/** Consistent error body returned by the backend (`ErrorBody`). */
export interface ErrorBody {
  code: string;
  message: string;
  details: FieldError[];
}
