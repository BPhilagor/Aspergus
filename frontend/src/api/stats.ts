import { apiRequest } from './client';
import type { ClassStats, Diagnosis, StudentStats } from './types';

/**
 * Fetches the dashboard of a class owned by the teacher (STAT-01, STAT-02).
 *
 * @param classId - Class identifier.
 * @returns Per-skill and per-student results, weak skills and frequent mistakes.
 * @throws {ApiError} When the class is not visible or the user is not its teacher.
 */
export function fetchClassStats(classId: number): Promise<ClassStats> {
  return apiRequest<ClassStats>(`/classes/${classId}/stats`);
}

/**
 * Fetches the current student's mastery per skill in a class (STAT-04).
 *
 * @param classId - Class identifier.
 * @returns The student's per-skill results.
 * @throws {ApiError} When the student is not a member of the class.
 */
export function fetchMyStats(classId: number): Promise<StudentStats> {
  return apiRequest<StudentStats>(`/classes/${classId}/stats/me`);
}

/**
 * Asks the diagnosis agent for a short summary of the class gaps (STAT-03).
 *
 * @param classId - Class identifier.
 * @returns The summary, the model ID and the sanitized payload.
 * @throws {ApiError} When the class has no answers yet or the model is unavailable.
 */
export function diagnoseClass(classId: number): Promise<Diagnosis> {
  return apiRequest<Diagnosis>(`/classes/${classId}/diagnosis`, { method: 'POST' });
}
