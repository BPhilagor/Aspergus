import { apiRequest } from './client';
import type { Remediation } from './types';

/**
 * Creates a review of the student's weakest skills: a theory reminder and a
 * private practice session (REM-01, REM-02).
 *
 * @param classId - Class identifier.
 * @returns The new review.
 * @throws {ApiError} `422` when nothing needs review or no exercise is available.
 */
export function startRemediation(classId: number): Promise<Remediation> {
  return apiRequest<Remediation>(`/classes/${classId}/remediation`, { method: 'POST' });
}

/**
 * Lists the student's reviews in a class, newest first.
 *
 * @param classId - Class identifier.
 * @returns The reviews.
 * @throws {ApiError} When the student is not a member of the class.
 */
export function fetchRemediations(classId: number): Promise<Remediation[]> {
  return apiRequest<Remediation[]>(`/classes/${classId}/remediations`);
}

/**
 * Fetches one of the student's reviews.
 *
 * @param remediationId - Review identifier.
 * @returns The review.
 * @throws {ApiError} When the review is not found.
 */
export function fetchRemediation(remediationId: number): Promise<Remediation> {
  return apiRequest<Remediation>(`/remediations/${remediationId}`);
}
