import { describe, expect, it } from 'vitest';
import type { ExerciseSession, SessionStatus } from '../../api/types';
import { countByFilter, filterSessions } from './sessionFilters';

function session(id: number, status: SessionStatus): ExerciseSession {
  return {
    id,
    class_id: 1,
    title: `S${id}`,
    description: '',
    language: 'fr',
    published: true,
    exercise_count: 2,
    answered: 0,
    round_number: 1,
    best_correct: 0,
    status,
    review_of: null,
  };
}

const SESSIONS = [session(3, 'done'), session(2, 'to_review'), session(1, 'not_done')];

describe('session filters', () => {
  it('keeps every session for "all" and one status otherwise, in order', () => {
    expect(filterSessions(SESSIONS, 'all').map((s) => s.id)).toEqual([3, 2, 1]);
    expect(filterSessions(SESSIONS, 'to_review').map((s) => s.id)).toEqual([2]);
    expect(filterSessions(SESSIONS, 'done').map((s) => s.id)).toEqual([3]);
  });

  it('counts the sessions behind each filter', () => {
    expect(countByFilter([...SESSIONS, session(4, 'done')])).toEqual({
      all: 4,
      not_done: 1,
      to_review: 1,
      done: 2,
    });
  });
});
