import { apiRequest } from './client';
import type { GenerationPayload, GenerationResult } from './types';

/**
 * Asks Apertus for exercises; the backend verifies them by code and stores the
 * accepted ones unvalidated (GEN-01..04).
 *
 * @param sessionId - Session receiving the exercises.
 * @param payload - Objectives, skills, count, difficulty, types and language.
 * @returns The stored exercises, the rejected templates and the sources used.
 * @throws {ApiError} When the request is invalid or the model is unavailable.
 */
export function generateExercises(
  sessionId: number,
  payload: GenerationPayload,
): Promise<GenerationResult> {
  return apiRequest<GenerationResult>(`/sessions/${sessionId}/generate`, {
    method: 'POST',
    body: payload,
  });
}
