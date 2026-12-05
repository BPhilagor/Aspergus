import type { ExerciseSession, SessionStatus } from '../../api/types';

/** Filters of the student's session list, in display order (D-58). */
export const SESSION_FILTERS = ['all', 'not_done', 'to_review', 'done'] as const;

/** One filter of the student's session list: every session, or one status. */
export type SessionFilter = (typeof SESSION_FILTERS)[number];

/**
 * Whether a session passes a filter.
 *
 * @param session - Session with the student's status.
 * @param filter - Selected filter.
 * @returns True when the session should be listed.
 */
function matches(session: ExerciseSession, filter: SessionFilter): boolean {
  return filter === 'all' || session.status === filter;
}

/**
 * Keeps the sessions that pass a filter, in their original order.
 *
 * @param sessions - Sessions of the class, with the student's status.
 * @param filter - Selected filter.
 * @returns The matching sessions.
 */
export function filterSessions(
  sessions: ExerciseSession[],
  filter: SessionFilter,
): ExerciseSession[] {
  return sessions.filter((session) => matches(session, filter));
}

/**
 * Counts the sessions behind each filter, for the filter labels.
 *
 * @param sessions - Sessions of the class, with the student's status.
 * @returns The number of sessions per filter.
 */
export function countByFilter(sessions: ExerciseSession[]): Record<SessionFilter, number> {
  const entries = SESSION_FILTERS.map(
    (filter) => [filter, filterSessions(sessions, filter).length] as const,
  );
  return Object.fromEntries(entries) as Record<SessionFilter, number>;
}

/** Tailwind classes of each status badge; the label always carries the meaning. */
export const STATUS_BADGE_CLASSES: Record<SessionStatus, string> = {
  not_done: 'bg-slate-100 text-slate-700',
  to_review: 'bg-amber-100 text-amber-900',
  done: 'bg-green-100 text-green-900',
};
