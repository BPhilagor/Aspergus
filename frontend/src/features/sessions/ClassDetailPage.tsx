import { useCallback } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { fetchClass } from '../../api/classes';
import { createSession, fetchSessions } from '../../api/sessions';
import type { ExerciseSession, SessionCreatePayload } from '../../api/types';
import { ErrorMessage } from '../../components/ErrorMessage';
import { classDashboardPath, sessionEditorPath, sessionPlayerPath } from '../../lib/constants';
import { useAsync } from '../../lib/useAsync';
import { useNumericParam } from '../../lib/useNumericParam';
import { useAuth } from '../auth/authContext';
import { StudentList } from '../classes/StudentList';
import { DocumentsPanel } from '../documents/DocumentsPanel';
import { MyProgressPanel } from '../stats/MyProgressPanel';
import { CreateSessionForm } from './CreateSessionForm';

/**
 * Whether the viewing student answered every exercise of a session.
 *
 * @param session - Session with the student's progress.
 * @returns True when nothing is left to answer.
 */
function isDone(session: ExerciseSession): boolean {
  return session.answered !== null && session.answered >= session.exercise_count;
}

/**
 * Label of the student's action on a session: start, continue or see results.
 *
 * @param session - Session with the student's progress.
 * @returns A translation key.
 */
function studentActionKey(session: ExerciseSession): string {
  if (isDone(session)) return 'sessions.results';
  return session.answered ? 'sessions.continue' : 'sessions.start';
}

/**
 * One session row: teachers open the editor, students open the player.
 *
 * @param props.session - Session to show.
 * @param props.isTeacher - Whether the viewer is the teacher.
 */
function SessionRow({ session, isTeacher }: { session: ExerciseSession; isTeacher: boolean }) {
  const { t } = useTranslation();
  const target = isTeacher ? sessionEditorPath(session.id) : sessionPlayerPath(session.id);
  return (
    <li className="flex items-center justify-between gap-4 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
      <div>
        <p className="font-semibold">{session.title}</p>
        <p className="text-sm text-slate-500">
          {t('sessions.exerciseCount', { count: session.exercise_count })} ·{' '}
          {t(`language.${session.language}`)}
          {session.answered !== null && (
            <span className={isDone(session) ? 'text-green-700' : ''}>
              {' '}
              ·{' '}
              {t('sessions.progress', {
                answered: session.answered,
                total: session.exercise_count,
              })}
              {session.round_number !== null &&
                ` · ${t('sessions.round', { number: session.round_number })}`}
              {session.best_correct !== null &&
                session.best_correct > 0 &&
                ` · ${t('sessions.bestScore', {
                  correct: session.best_correct,
                  total: session.exercise_count,
                })}`}
            </span>
          )}
          {isTeacher && (
            <span className={session.published ? 'text-green-700' : 'text-amber-700'}>
              {' '}
              · {t(session.published ? 'sessions.published' : 'sessions.draft')}
            </span>
          )}
        </p>
      </div>
      <Link
        to={target}
        className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-dark"
      >
        {t(isTeacher ? 'sessions.edit' : studentActionKey(session))}
      </Link>
    </li>
  );
}

/** Class page: sessions of the class, plus authoring tools for its teacher. */
export function ClassDetailPage() {
  const { t } = useTranslation();
  const classId = useNumericParam('classId');
  const { user } = useAuth();
  const isTeacher = user?.role === 'teacher';
  const loadClass = useCallback(() => fetchClass(classId), [classId]);
  const loadSessions = useCallback(() => fetchSessions(classId), [classId]);
  const classroom = useAsync(loadClass);
  const sessions = useAsync(loadSessions);

  async function handleCreate(payload: SessionCreatePayload) {
    await createSession(classId, payload);
    await sessions.reload();
  }

  return (
    <div className="grid gap-6 md:grid-cols-[1fr_20rem]">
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
        {sessions.data?.length === 0 && <p className="text-slate-500">{t('sessions.empty')}</p>}
        <ul className="flex flex-col gap-3">
          {sessions.data?.map((session) => (
            <SessionRow key={session.id} session={session} isTeacher={isTeacher} />
          ))}
        </ul>
      </section>
      <aside className="flex min-w-0 flex-col gap-6">
        {isTeacher && <CreateSessionForm onCreate={handleCreate} />}
        {!isTeacher && <MyProgressPanel classId={classId} />}
        <DocumentsPanel classId={classId} isTeacher={isTeacher} />
        {isTeacher && (
          <section className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
            <h2 className="mb-3 text-lg font-semibold">{t('classes.students')}</h2>
            <StudentList classId={classId} />
          </section>
        )}
      </aside>
    </div>
  );
}
