import { useCallback, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { fetchClass } from '../../api/classes';
import { createSession, fetchSessions } from '../../api/sessions';
import type { ExerciseSession, SessionCreatePayload } from '../../api/types';
import { ErrorMessage } from '../../components/ErrorMessage';
import { classDashboardPath, sessionEditorPath, sessionPath } from '../../lib/constants';
import { useAsync } from '../../lib/useAsync';
import { useNumericParam } from '../../lib/useNumericParam';
import { useAuth } from '../auth/authContext';
import { StudentList } from '../classes/StudentList';
import { CreateSessionForm } from './CreateSessionForm';
import {
  countByFilter,
  filterSessions,
  SESSION_FILTERS,
  STATUS_BADGE_CLASSES,
  type SessionFilter,
} from './sessionFilters';

/**
 * One session row: teachers open the editor, students open the session page.
 *
 * @param props.session - Session to show.
 * @param props.isTeacher - Whether the viewer is the teacher.
 */
function SessionRow({ session, isTeacher }: { session: ExerciseSession; isTeacher: boolean }) {
  const { t } = useTranslation();
  const target = isTeacher ? sessionEditorPath(session.id) : sessionPath(session.id);
  return (
    <li className="flex items-center justify-between gap-4 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
      <div className="min-w-0">
        <p className="font-semibold wrap-anywhere">{session.title}</p>
        <p className="flex flex-wrap items-center gap-x-2 text-sm text-slate-500">
          {session.status && (
            <span className={`rounded-full px-2 py-0.5 ${STATUS_BADGE_CLASSES[session.status]}`}>
              {t(`sessions.status.${session.status}`)}
            </span>
          )}
          <span>
            {t('sessions.exerciseCount', { count: session.exercise_count })} ·{' '}
            {t(`language.${session.language}`)}
            {session.best_correct !== null &&
              session.best_correct > 0 &&
              ` · ${t('sessions.bestScore', {
                correct: session.best_correct,
                total: session.exercise_count,
              })}`}
          </span>
          {isTeacher && (
            <span className={session.published ? 'text-green-700' : 'text-amber-700'}>
              {t(session.published ? 'sessions.published' : 'sessions.draft')}
            </span>
          )}
        </p>
      </div>
      <Link
        to={target}
        className="shrink-0 rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-dark"
      >
        {t(isTeacher ? 'sessions.edit' : 'sessions.open')}
      </Link>
    </li>
  );
}

interface FilterBarProps {
  sessions: ExerciseSession[];
  value: SessionFilter;
  onChange: (filter: SessionFilter) => void;
}

/** Toggle buttons filtering the student's sessions by status (D-58). */
function FilterBar({ sessions, value, onChange }: FilterBarProps) {
  const { t } = useTranslation();
  const counts = countByFilter(sessions);
  return (
    <div role="group" aria-label={t('sessions.filterLabel')} className="flex flex-wrap gap-2">
      {SESSION_FILTERS.map((filter) => (
        <button
          key={filter}
          type="button"
          aria-pressed={value === filter}
          onClick={() => onChange(filter)}
          className={`rounded-full px-3 py-1 text-sm ring-1 focus-visible:outline-2 focus-visible:outline-accent ${
            value === filter
              ? 'bg-accent text-white ring-accent'
              : 'bg-white text-slate-700 ring-slate-300 hover:bg-slate-50'
          }`}
        >
          {t(`sessions.filters.${filter}`)} ({counts[filter]})
        </button>
      ))}
    </div>
  );
}

/**
 * Class page: the sessions of the class. Students filter them by status and
 * open a session page; the teacher also gets the authoring tools.
 */
export function ClassDetailPage() {
  const { t } = useTranslation();
  const classId = useNumericParam('classId');
  const { user } = useAuth();
  const isTeacher = user?.role === 'teacher';
  const loadClass = useCallback(() => fetchClass(classId), [classId]);
  const loadSessions = useCallback(() => fetchSessions(classId), [classId]);
  const classroom = useAsync(loadClass);
  const sessions = useAsync(loadSessions);
  const [filter, setFilter] = useState<SessionFilter>('all');
  const listed = filterSessions(sessions.data ?? [], isTeacher ? 'all' : filter);

  async function handleCreate(payload: SessionCreatePayload) {
    await createSession(classId, payload);
    await sessions.reload();
  }

  return (
    <div className={isTeacher ? 'grid gap-6 md:grid-cols-[1fr_20rem]' : 'mx-auto w-full max-w-3xl'}>
      <section className="flex min-w-0 flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <h1 className="text-2xl font-bold">{classroom.data?.name ?? t('common.loading')}</h1>
          {isTeacher && (
            <Link
              to={classDashboardPath(classId)}
              className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-dark"
            >
              📊 {t('stats.openDashboard')}
            </Link>
          )}
        </div>
        <ErrorMessage error={classroom.error ?? sessions.error} />
        <h2 className="text-lg font-semibold">{t('sessions.title')}</h2>
        {!isTeacher && sessions.data && sessions.data.length > 0 && (
          <FilterBar sessions={sessions.data} value={filter} onChange={setFilter} />
        )}
        {sessions.data?.length === 0 && <p className="text-slate-500">{t('sessions.empty')}</p>}
        {sessions.data && sessions.data.length > 0 && listed.length === 0 && (
          <p className="text-slate-500">{t('sessions.emptyFilter')}</p>
        )}
        <ul className="flex flex-col gap-3">
          {listed.map((session) => (
            <SessionRow key={session.id} session={session} isTeacher={isTeacher} />
          ))}
        </ul>
      </section>
      {isTeacher && (
        <aside className="flex min-w-0 flex-col gap-6">
          <CreateSessionForm onCreate={handleCreate} />
          <section className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
            <h2 className="mb-3 text-lg font-semibold">{t('classes.students')}</h2>
            <StudentList classId={classId} />
          </section>
        </aside>
      )}
    </div>
  );
}
