import { useCallback, useState, type ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { fetchClass } from '../../api/classes';
import { fetchSessions } from '../../api/sessions';
import { fetchClassStats } from '../../api/stats';
import type { ExerciseSession } from '../../api/types';
import { ErrorMessage } from '../../components/ErrorMessage';
import { classPath } from '../../lib/constants';
import { useAsync } from '../../lib/useAsync';
import { useNumericParam } from '../../lib/useNumericParam';
import { TutorRepliesCard } from '../feedback/TutorRepliesCard';
import { DiagnosisCard } from './DiagnosisCard';
import { Heatmap } from './Heatmap';
import { MasteryBars } from './MasteryBars';
import { SessionSelect, type ScopeOption } from './SessionSelect';

/**
 * A titled dashboard card.
 *
 * @param props.title - Card heading.
 * @param props.children - Card content.
 */
function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-3 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
      <h2 className="text-lg font-semibold">{title}</h2>
      {children}
    </section>
  );
}

/** Title of a session by id, or `null` when it is unknown. */
function titleOf(sessions: ExerciseSession[], id: number | null): string | null {
  return sessions.find((session) => session.id === id)?.title ?? null;
}

/** Selector options: the sessions of the class (review sessions are private). */
function scopeOptions(sessions: ExerciseSession[]): ScopeOption[] {
  return sessions.map((session) => ({ id: session.id, label: session.title }));
}

/** Teacher's class dashboard: heatmap, skills, gaps and frequent mistakes (UI-02). */
export function ClassDashboardPage() {
  const { t } = useTranslation();
  const classId = useNumericParam('classId');
  const [sessionId, setSessionId] = useState<number | null>(null);
  const loadClass = useCallback(() => fetchClass(classId), [classId]);
  const loadSessions = useCallback(() => fetchSessions(classId), [classId]);
  const loadStats = useCallback(() => fetchClassStats(classId, sessionId), [classId, sessionId]);
  const classroom = useAsync(loadClass);
  const sessions = useAsync(loadSessions);
  const stats = useAsync(loadStats);
  const data = stats.data;

  return (
    <div className="flex flex-col gap-6">
      <header>
        <Link to={classPath(classId)} className="text-sm text-accent underline">
          ← {t('editor.backToClass')}
        </Link>
        <h1 className="text-2xl font-bold">
          {t('stats.dashboardTitle', { name: classroom.data?.name ?? '' })}
        </h1>
        <SessionSelect
          options={scopeOptions(sessions.data ?? [])}
          value={sessionId}
          onChange={setSessionId}
        />
        {data && <p className="text-slate-500">{t('stats.answered', { count: data.answered })}</p>}
        {data && data.session_id !== null && (
          <p className="text-sm text-slate-500">
            {t('stats.scopeOf', { title: titleOf(sessions.data ?? [], data.session_id) ?? '' })}
          </p>
        )}
      </header>
      <ErrorMessage error={classroom.error ?? stats.error} />
      {data?.answered === 0 && <p className="text-slate-500">{t('stats.empty')}</p>}
      {data && data.answered > 0 && (
        <>
          <Card title={t('stats.weakSkills')}>
            {data.weak_skills.length === 0 ? (
              <p className="text-green-700">{t('stats.noWeakSkill')}</p>
            ) : (
              <ul className="flex flex-wrap gap-2">
                {data.weak_skills.map((skill) => (
                  <li key={skill} className="rounded-full bg-red-50 px-3 py-1 font-mono text-sm">
                    {skill}
                  </li>
                ))}
              </ul>
            )}
          </Card>
          <DiagnosisCard
            key={data.session_id ?? 'latest'}
            classId={classId}
            sessionId={data.session_id}
          />
          <Card title={t('stats.heatmap')}>
            <Heatmap skills={data.skills} students={data.students} />
          </Card>
          <div className="grid gap-6 lg:grid-cols-2">
            <Card title={t('stats.classSkills')}>
              <MasteryBars skills={data.skills} />
            </Card>
            <Card title={t('stats.mistakes')}>
              {data.misconceptions.length === 0 && data.wrong_answers.length === 0 && (
                <p className="text-slate-500">{t('stats.noMistake')}</p>
              )}
              <ul className="flex flex-col gap-2 text-sm">
                {data.misconceptions.map((m) => (
                  <li key={`${m.skill}-${m.misconception}`}>
                    <span className="font-mono">{m.misconception}</span>{' '}
                    <span className="text-slate-500">
                      {t('stats.misconceptionCount', { count: m.count, students: m.students })}
                    </span>
                  </li>
                ))}
                {data.wrong_answers.map((w) => (
                  <li key={`${w.exercise_id}-${w.answer}`}>
                    {t('stats.wrongAnswer', { answer: w.answer, count: w.count })}{' '}
                    <span className="text-slate-500">— {w.prompt}</span>
                  </li>
                ))}
              </ul>
            </Card>
          </div>
        </>
      )}
      <TutorRepliesCard classId={classId} />
    </div>
  );
}
