import { postEventStream } from './stream';
import type { GenerationPayload, GenerationProgress, GenerationResult } from './types';

/** Intermediate event of `POST /sessions/{id}/generate/stream`. */
const PROGRESS_EVENT = 'progress';

/**
 * Asks Apertus for exercises; the backend verifies them by code and stores the
 * accepted ones unvalidated (GEN-01..04). Progress arrives while the model writes.
 *
 * @param sessionId - Session receiving the exercises.
 * @param payload - Objectives, skills, count, difficulty, types and language.
 * @param onProgress - Called with the current step and the tokens received so far.
 * @returns The stored exercises, the rejected templates and the sources used.
 * @throws {ApiError} When the request is invalid or the model is unavailable.
 */
export function generateExercises(
  sessionId: number,
  payload: GenerationPayload,
  onProgress: (progress: GenerationProgress) => void,
): Promise<GenerationResult> {
  return postEventStream<GenerationResult>(
    `/sessions/${sessionId}/generate/stream`,
    payload,
    PROGRESS_EVENT,
    (data) => onProgress(data as GenerationProgress),
  );
}
