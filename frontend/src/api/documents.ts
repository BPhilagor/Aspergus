import { API_BASE_URL } from '../lib/constants';
import { apiRequest } from './client';
import type { CourseDocument } from './types';

/**
 * Lists the documents of a class.
 *
 * @param classId - Class identifier.
 * @returns The documents.
 * @throws {ApiError} When the class is not visible.
 */
export function fetchDocuments(classId: number): Promise<CourseDocument[]> {
  return apiRequest<CourseDocument[]>(`/classes/${classId}/documents`);
}

/**
 * Uploads a PDF, Markdown or text document to a class (teacher only).
 *
 * @param classId - Class identifier.
 * @param file - Selected file.
 * @param title - Optional display title.
 * @returns The created document.
 * @throws {ApiError} With `validation_error` when the type or size is not accepted.
 */
export function uploadDocument(
  classId: number,
  file: File,
  title?: string,
): Promise<CourseDocument> {
  const form = new FormData();
  form.append('file', file);
  if (title) form.append('title', title);
  return apiRequest<CourseDocument>(`/classes/${classId}/documents`, {
    method: 'POST',
    body: form,
  });
}

/**
 * Deletes a document (teacher only).
 *
 * @param documentId - Document identifier.
 * @throws {ApiError} When the user does not own the class.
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
