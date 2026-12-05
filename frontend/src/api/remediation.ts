import { apiRequest } from './client';
import type { Remediation } from './types';

/**
 * Creates a review of skills the student chose in a session: a theory reminder
 * and a private practice session (REM-01, REM-02).
 *
 * @param sessionId - Class session the review starts from.
 * @param skills - Skills to review, all not mastered in that session.
 * @returns The new review.
 * @throws {ApiError} `422` when a skill cannot be reviewed or no exercise is available.
 */
export function startRemediation(sessionId: number, skills: string[]): Promise<Remediation> {
  return apiRequest<Remediation>(`/sessions/${sessionId}/remediation`, {
    method: 'POST',
    body: { skills },
  });
}

/**
 * Lists the student's reviews started from a session, newest first.
 *
 * @param sessionId - Class session identifier.
 * @returns The reviews.
 * @throws {ApiError} When the session is not visible to the student.
 */
export function fetchRemediations(sessionId: number): Promise<Remediation[]> {
  return apiRequest<Remediation[]>(`/sessions/${sessionId}/remediations`);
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
