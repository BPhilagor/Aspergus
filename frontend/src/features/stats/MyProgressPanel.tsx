import { useCallback, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useNavigate } from 'react-router';
import { fetchRemediations, startRemediation } from '../../api/remediation';
import { fetchSessions } from '../../api/sessions';
import { fetchMyStats } from '../../api/stats';
import type { ExerciseSession, Remediation } from '../../api/types';
import { Button } from '../../components/Button';
import { ErrorMessage } from '../../components/ErrorMessage';
import { LlmActivity } from '../../components/LlmActivity';
import { reviewPath } from '../../lib/constants';
import { useAsync } from '../../lib/useAsync';
import type { ReviewLocationState } from '../remediation/RemediationPage';
import { MasteryBars } from './MasteryBars';
import { SessionSelect, type ScopeOption } from './SessionSelect';

/**
 * Selector options: the class sessions, then the student's own review sessions.
 * Review sessions are private, so they never appear in the class list (D-44),
 * but their attempts are what makes mastery rise (REM-03).
 *
 * @param sessions - Published sessions of the class.
 * @param reviews - The student's reviews, newest first.
 * @param reviewLabel - Label prefix for a review session.
 * @returns Options for the selector.
 */
function scopeOptions(
  sessions: ExerciseSession[],
  reviews: Remediation[],
  reviewLabel: string,
): ScopeOption[] {
  const classes = sessions.map((session) => ({ id: session.id, label: session.title }));
  const own = reviews.map((review) => ({
    id: review.session_id,
    label: `${reviewLabel} · ${review.skills.join(', ')}`,
  }));
  return [...classes, ...own];
}

/**
 * The student's own mastery per skill, scoped to one session (STAT-04, UI-08),
 * with "Review my gaps" (REM-01) and links to previous reviews. The default
 * scope is the session they answered last; earlier sessions stay available.
 *
 * @param props.classId - Class identifier.
 */
export function MyProgressPanel({ classId }: { classId: number }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [sessionId, setSessionId] = useState<number | null>(null);
  const loadStats = useCallback(() => fetchMyStats(classId, sessionId), [classId, sessionId]);
  const loadSessions = useCallback(() => fetchSessions(classId), [classId]);
  const loadReviews = useCallback(() => fetchRemediations(classId), [classId]);
  const stats = useAsync(loadStats);
  const sessions = useAsync(loadSessions);
  const reviews = useAsync(loadReviews);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const hasGaps = stats.data?.skills.some((skill) => skill.level !== 'mastered') ?? false;
  const options = scopeOptions(sessions.data ?? [], reviews.data ?? [], t('remediation.title'));
  const scopeTitle = options.find((option) => option.id === stats.data?.session_id)?.label ?? '';

  async function review() {
    setPending(true);
    setError(null);
    try {
      const created = await startRemediation(classId);
      const state: ReviewLocationState = { sent: created.sent_to_model };
      await navigate(reviewPath(created.id), { state });
    } catch (caught) {
      setError(caught);
      setPending(false);
    }
  }

  return (
    <section className="flex min-w-0 flex-col gap-3 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
      <h2 className="text-lg font-semibold">{t('stats.myProgress')}</h2>
      <ErrorMessage error={stats.error ?? sessions.error ?? reviews.error ?? error} />
      <SessionSelect options={options} value={sessionId} onChange={setSessionId} />
      {stats.data?.answered === 0 && <p className="text-slate-500">{t('stats.myEmpty')}</p>}
      {stats.data && stats.data.answered > 0 && <MasteryBars skills={stats.data.skills} />}
      {stats.data?.session_id != null && (
        <p className="text-sm text-slate-500">{t('stats.scopeOf', { title: scopeTitle })}</p>
      )}
      {hasGaps && (
        <Button type="button" disabled={pending} onClick={() => void review()}>
          {t(pending ? 'remediation.pending' : 'remediation.start')}
        </Button>
      )}
      {pending && <LlmActivity label={t('remediation.pending')} />}
      {reviews.data && reviews.data.length > 0 && (
        <div className="flex flex-col gap-1 text-sm">
          <h3 className="font-medium text-slate-700">{t('remediation.previous')}</h3>
          <ul className="flex flex-col gap-1">
            {reviews.data.map((item) => (
              <li key={item.id}>
                <Link to={reviewPath(item.id)} className="text-accent underline wrap-anywhere">
                  {item.skills.join(', ')}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
