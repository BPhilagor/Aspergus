import { apiRequest } from './client';
import type {
  Exercise,
  ExercisePreview,
  ExerciseSession,
  SessionCreatePayload,
  SessionUpdatePayload,
  SkillTarget,
} from './types';

/**
 * Lists the sessions of a class (all for its teacher, published ones for students).
 *
 * @param classId - Class identifier.
 * @returns The sessions.
 * @throws {ApiError} When the class is not visible to the user.
 */
export function fetchSessions(classId: number): Promise<ExerciseSession[]> {
  return apiRequest<ExerciseSession[]>(`/classes/${classId}/sessions`);
}

/**
 * Creates an unpublished session in a class.
 *
 * @param classId - Class identifier.
 * @param payload - Title, description and language.
 * @returns The created session.
 * @throws {ApiError} When the user does not own the class.
 */
export function createSession(
  classId: number,
  payload: SessionCreatePayload,
): Promise<ExerciseSession> {
  return apiRequest<ExerciseSession>(`/classes/${classId}/sessions`, {
    method: 'POST',
    body: payload,
  });
}

/**
 * Fetches one session.
 *
 * @param sessionId - Session identifier.
 * @returns The session.
 * @throws {ApiError} When the session is not visible to the user.
 */
export function fetchSession(sessionId: number): Promise<ExerciseSession> {
  return apiRequest<ExerciseSession>(`/sessions/${sessionId}`);
}

/**
 * Edits, publishes or unpublishes a session.
 *
 * @param sessionId - Session identifier.
 * @param payload - Fields to change.
 * @returns The updated session.
 * @throws {ApiError} When publishing a session without validated exercises.
 */
export function updateSession(
  sessionId: number,
  payload: SessionUpdatePayload,
): Promise<ExerciseSession> {
  return apiRequest<ExerciseSession>(`/sessions/${sessionId}`, { method: 'PATCH', body: payload });
}

/**
 * Lists the exercises of a session with their templates (teacher only).
 *
 * @param sessionId - Session identifier.
 * @returns The exercises, in order.
 * @throws {ApiError} When the user does not own the session.
 */
export function fetchExercises(sessionId: number): Promise<Exercise[]> {
  return apiRequest<Exercise[]>(`/sessions/${sessionId}/exercises`);
}

/**
 * Adds raw templates to a session, all or nothing.
 *
 * @param sessionId - Session identifier.
 * @param templates - Decoded JSON templates.
 * @returns The created exercises.
 * @throws {ApiError} With `invalid_template` and field details when a template is invalid.
 */
export function addExercises(sessionId: number, templates: unknown[]): Promise<Exercise[]> {
  return apiRequest<Exercise[]>(`/sessions/${sessionId}/exercises`, {
    method: 'POST',
    body: { templates },
  });
}

/**
 * Deletes an exercise.
 *
 * @param exerciseId - Exercise identifier.
 * @throws {ApiError} When the user does not own the exercise.
 */
export async function deleteExercise(exerciseId: number): Promise<void> {
  await apiRequest<unknown>(`/exercises/${exerciseId}`, { method: 'DELETE' });
}

/**
 * Draws a sample instance of an exercise with its solution.
 *
 * @param exerciseId - Exercise identifier.
 * @returns The preview.
 * @throws {ApiError} When the user does not own the exercise.
 */
export function previewExercise(exerciseId: number): Promise<ExercisePreview> {
  return apiRequest<ExercisePreview>(`/exercises/${exerciseId}/preview`);
}

/**
 * Approves a generated exercise so students can see it (GEN-04).
 *
 * @param exerciseId - Exercise to approve.
 * @returns The approved exercise.
 * @throws {ApiError} When the exercise is not found or not owned.
 */
export function approveExercise(exerciseId: number): Promise<Exercise> {
  return apiRequest<Exercise>(`/exercises/${exerciseId}/approve`, { method: 'POST' });
}

/**
 * Replaces the template of an exercise; this also validates it (SES-05, FB-01).
 *
 * @param exerciseId - Exercise to edit.
 * @param template - New raw template, validated by the backend.
 * @returns The updated exercise.
 * @throws {ApiError} `422 invalid_template` with field-level details.
 */
export function updateExercise(exerciseId: number, template: unknown): Promise<Exercise> {
  return apiRequest<Exercise>(`/exercises/${exerciseId}`, {
    method: 'PUT',
    body: { template },
  });
}

/**
 * Lists the skills of a session with the attempts needed to validate each one (D-59).
 *
 * @param sessionId - Session identifier.
 * @returns One entry per skill, sorted by skill tag.
 * @throws {ApiError} When the user does not own the session.
 */
export function fetchSkillTargets(sessionId: number): Promise<SkillTarget[]> {
  return apiRequest<SkillTarget[]>(`/sessions/${sessionId}/skills`);
}

/**
 * Sets the attempts needed to validate some skills of a session (D-59).
 *
 * @param sessionId - Session identifier.
 * @param targets - New value per skill; skills left out keep theirs.
 * @returns Every skill of the session with its value.
 * @throws {ApiError} `422` when a skill is not in the session or a value is out of range.
 */
export function saveSkillTargets(
  sessionId: number,
  targets: { skill: string; required: number }[],
): Promise<SkillTarget[]> {
  return apiRequest<SkillTarget[]>(`/sessions/${sessionId}/skills`, {
    method: 'PUT',
    body: { targets },
  });
}
