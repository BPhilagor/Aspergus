import { useCallback } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, Navigate } from 'react-router';
import { fetchSession } from '../../api/sessions';
import { fetchSessionProgress } from '../../api/stats';
import type { ExerciseSession } from '../../api/types';
import { ErrorMessage } from '../../components/ErrorMessage';
import { classPath, sessionEditorPath, sessionPath, sessionPlayerPath } from '../../lib/constants';
import { useAsync } from '../../lib/useAsync';
import { useNumericParam } from '../../lib/useNumericParam';
import { useAuth } from '../auth/authContext';
import { CourseTranslationGate } from '../translation/CourseTranslationGate';
import { DocumentsPanel } from '../documents/DocumentsPanel';
import { ReviewGapsPanel } from '../remediation/ReviewGapsPanel';
import { MyProgressPanel } from '../stats/MyProgressPanel';
import { STATUS_BADGE_CLASSES } from './sessionFilters';

/**
 * Label of the student's action on a session: start, continue or see results.
 *
 * @param session - Session with the student's progress.
 * @returns A translation key.
 */
function studentActionKey(session: ExerciseSession): string {
  if (session.answered !== null && session.answered >= session.exercise_count) {
    return 'sessions.results';
  }
  return session.answered ? 'sessions.continue' : 'sessions.start';
}

/** Title, status and the link to the player. */
function SessionHeader({ session }: { session: ExerciseSession }) {
  const { t } = useTranslation();
  return (
    <header className="flex flex-wrap items-end justify-between gap-4">
      <div className="flex min-w-0 flex-col gap-1">
        <Link to={classPath(session.class_id)} className="text-sm text-accent underline">
          ← {t('editor.backToClass')}
        </Link>
        <h1 className="text-2xl font-bold wrap-anywhere">{session.title}</h1>
        {session.description && <p className="text-slate-600">{session.description}</p>}
        <p className="flex flex-wrap items-center gap-2 text-sm text-slate-500">
          {session.status && (
            <span className={`rounded-full px-2 py-0.5 ${STATUS_BADGE_CLASSES[session.status]}`}>
              {t(`sessions.status.${session.status}`)}
            </span>
          )}
          {t('sessions.exerciseCount', { count: session.exercise_count })}
          {session.round_number !== null &&
            ` · ${t('sessions.round', { number: session.round_number })}`}
        </p>
      </div>
      <Link
        to={sessionPlayerPath(session.id)}
        className="rounded-lg bg-accent px-5 py-3 font-medium text-white hover:bg-accent-dark"
      >
        {t(studentActionKey(session))} →
      </Link>
    </header>
  );
}

/**
 * A student's page of one session (UI-08): the way into the player, their
 * progress and its evolution, "Review my gaps" with a choice of skills, and the
 * course documents of the session. Teachers are sent to the editor, and a review
 * session to the class session it was started from.
 */
export function SessionPage() {
  const sessionId = useNumericParam('sessionId');
  return (
    <CourseTranslationGate sessionId={sessionId}>
      <SessionContent sessionId={sessionId} />
    </CourseTranslationGate>
  );
}

/** The session page, once its texts are in the student's language (D-66). */
function SessionContent({ sessionId }: { sessionId: number }) {
  const { user } = useAuth();
  const isTeacher = user?.role === 'teacher';
  const loadSession = useCallback(() => fetchSession(sessionId), [sessionId]);
  const loadProgress = useCallback(
    () => (isTeacher ? Promise.resolve(null) : fetchSessionProgress(sessionId)),
    [isTeacher, sessionId],
  );
  const session = useAsync(loadSession);
  const progress = useAsync(loadProgress);

  if (isTeacher) return <Navigate to={sessionEditorPath(sessionId)} replace />;
  if (session.data?.review_of != null) {
    return <Navigate to={sessionPath(session.data.review_of)} replace />;
  }
  return (
    <div className="flex flex-col gap-6">
      <ErrorMessage error={session.error ?? progress.error} />
      {session.data && <SessionHeader session={session.data} />}
      <div className="grid gap-6 md:grid-cols-[1fr_20rem]">
        <div className="flex min-w-0 flex-col gap-6">
          {progress.data && <MyProgressPanel progress={progress.data} />}
        </div>
        <aside className="flex min-w-0 flex-col gap-6">
          {progress.data && <ReviewGapsPanel sessionId={sessionId} skills={progress.data.skills} />}
          <DocumentsPanel sessionId={sessionId} isTeacher={false} />
        </aside>
      </div>
    </div>
  );
}
