import { API_BASE_URL } from '../lib/constants';
import { apiRequest } from './client';
import type { CourseDocument } from './types';

/**
 * Lists the course documents of a session.
 *
 * @param sessionId - Session identifier.
 * @returns The documents.
 * @throws {ApiError} When the session is not visible.
 */
export function fetchDocuments(sessionId: number): Promise<CourseDocument[]> {
  return apiRequest<CourseDocument[]>(`/sessions/${sessionId}/documents`);
}

/**
 * Uploads a PDF, Markdown or text document to a session (teacher only).
 *
 * @param sessionId - Session identifier.
 * @param file - Selected file.
 * @param title - Optional display title.
 * @returns The created document.
 * @throws {ApiError} With `validation_error` when the type or size is not accepted.
 */
export function uploadDocument(
  sessionId: number,
  file: File,
  title?: string,
): Promise<CourseDocument> {
  const form = new FormData();
  form.append('file', file);
  if (title) form.append('title', title);
  return apiRequest<CourseDocument>(`/sessions/${sessionId}/documents`, {
    method: 'POST',
    body: form,
  });
}

/**
 * Deletes a document (teacher only).
 *
 * @param documentId - Document identifier.
 * @throws {ApiError} When the user does not own the session.
 */
export async function deleteDocument(documentId: number): Promise<void> {
  await apiRequest<unknown>(`/documents/${documentId}`, { method: 'DELETE' });
}

/**
 * Builds the URL serving a document file inline.
 *
 * @param documentId - Document identifier.
 * @returns The URL, usable in a link.
 */
export function documentFileUrl(documentId: number): string {
  return `${API_BASE_URL}/documents/${documentId}/file`;
}
