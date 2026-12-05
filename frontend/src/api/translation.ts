import { apiRequest } from './client';
import type { DocumentText, TranslationStatus } from './types';

/**
 * Reads whether a session is shown in the user's language; no model is called.
 *
 * @param sessionId - Session identifier.
 * @returns The status, with the number of texts still to translate.
 * @throws {ApiError} When the session is not visible.
 */
export function fetchSessionTranslation(sessionId: number): Promise<TranslationStatus> {
  return apiRequest<TranslationStatus>(`/sessions/${sessionId}/translation`);
}

/**
 * Translates with Apertus and stores the missing texts of a session (title, exercises).
 *
 * @param sessionId - Session identifier.
 * @returns The status after the translation.
 * @throws {ApiError} When the session is not visible.
 */
export function translateSession(sessionId: number): Promise<TranslationStatus> {
  return apiRequest<TranslationStatus>(`/sessions/${sessionId}/translation`, { method: 'POST' });
}

/**
 * Fetches a course document as text, with the translations already stored.
 *
 * @param documentId - Document identifier.
 * @returns The document text and its translation status.
 * @throws {ApiError} When the document is not visible.
 */
export function fetchDocumentText(documentId: number): Promise<DocumentText> {
  return apiRequest<DocumentText>(`/documents/${documentId}/text`);
}

/**
 * Translates with Apertus and stores the missing chunks of a document.
 *
 * @param documentId - Document identifier.
 * @returns The document text after the translation.
 * @throws {ApiError} When the document is not visible.
 */
export function translateDocument(documentId: number): Promise<DocumentText> {
  return apiRequest<DocumentText>(`/documents/${documentId}/translation`, { method: 'POST' });
}
