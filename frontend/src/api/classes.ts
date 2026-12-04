import { apiRequest } from './client';
import type { Classroom, Student } from './types';

/**
 * Lists the classes the current user owns or belongs to.
 *
 * @returns The visible classes.
 * @throws {ApiError} When the request fails.
 */
export function fetchClasses(): Promise<Classroom[]> {
  return apiRequest<Classroom[]>('/classes');
}

/**
 * Creates a class owned by the current teacher.
 *
 * @param name - Name of the class.
 * @returns The created class, with its join code.
 * @throws {ApiError} When the user is not a teacher.
 */
export function createClass(name: string): Promise<Classroom> {
  return apiRequest<Classroom>('/classes', { method: 'POST', body: { name } });
}

/**
 * Joins a class with its code (students only).
 *
 * @param joinCode - Code given by the teacher.
 * @returns The joined class.
 * @throws {ApiError} When the code is unknown or already used by this student.
 */
export function joinClass(joinCode: string): Promise<Classroom> {
  return apiRequest<Classroom>('/classes/join', { method: 'POST', body: { join_code: joinCode } });
}

/**
 * Lists the students of a class owned by the current teacher.
 *
 * @param classId - Class identifier.
 * @returns The students.
 * @throws {ApiError} When the class is not owned by the user.
 */
export function fetchStudents(classId: number): Promise<Student[]> {
  return apiRequest<Student[]>(`/classes/${classId}/students`);
}

/**
 * Fetches one class visible to the current user.
 *
 * @param classId - Class identifier.
 * @returns The class.
 * @throws {ApiError} With status 404 when the class is not visible.
 */
export function fetchClass(classId: number): Promise<Classroom> {
  return apiRequest<Classroom>(`/classes/${classId}`);
}
