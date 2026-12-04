import { API_BASE_URL } from '../lib/constants';
import { apiRequest } from './client';
import type { Feedback, FeedbackPayload, TutorReplyReview } from './types';

/**
 * Rates a generated exercise or a tutor reply; replaces a previous rating (FB-01).
 *
 * @param payload - Kind, target, rating and comment.
 * @returns The stored rating.
 * @throws {ApiError} When the output is not found or not rateable.
 */
export function saveFeedback(payload: FeedbackPayload): Promise<Feedback> {
  return apiRequest<Feedback>('/feedback', { method: 'PUT', body: payload });
}

/**
 * Lists the teacher's ratings in a class.
 *
 * @param classId - Class identifier.
 * @returns The ratings.
 * @throws {ApiError} When the class is not owned by the teacher.
 */
export function fetchFeedback(classId: number): Promise<Feedback[]> {
  return apiRequest<Feedback[]>(`/classes/${classId}/feedback`);
}

/**
 * Lists the latest tutor replies of a class, for review.
 *
 * @param classId - Class identifier.
 * @returns Replies with their question and exercise, newest first.
 * @throws {ApiError} When the class is not owned by the teacher.
 */
export function fetchTutorReplies(classId: number): Promise<TutorReplyReview[]> {
  return apiRequest<TutorReplyReview[]>(`/classes/${classId}/tutor-replies`);
}

/**
 * URL of the anonymized JSONL export of the class ratings (FB-03).
 *
 * @param classId - Class identifier.
 * @returns A same-origin URL, downloaded with the session cookie.
 */
export function feedbackExportUrl(classId: number): string {
  return `${API_BASE_URL}/classes/${classId}/feedback/export`;
}

/**
 * Indexes ratings by kind and target, for quick lookup in lists.
 *
 * @param items - Ratings of a class.
 * @returns A map keyed by `feedbackKey`.
 */
export function indexFeedback(items: Feedback[]): Map<string, Feedback> {
  return new Map(items.map((item) => [feedbackKey(item.kind, item.target_id), item]));
}

/**
 * Key of a rated output in `indexFeedback`.
 *
 * @param kind - Output kind.
 * @param targetId - Output identifier.
 * @returns A string key such as `exercise:3`.
 */
export function feedbackKey(kind: Feedback['kind'], targetId: number): string {
  return `${kind}:${targetId}`;
}
