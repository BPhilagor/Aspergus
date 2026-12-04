import { useCallback, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useNavigate } from 'react-router';
import { fetchRemediations, startRemediation } from '../../api/remediation';
import { fetchMyStats } from '../../api/stats';
import { Button } from '../../components/Button';
import { ErrorMessage } from '../../components/ErrorMessage';
import { LlmActivity } from '../../components/LlmActivity';
import { reviewPath } from '../../lib/constants';
import { useAsync } from '../../lib/useAsync';
import type { ReviewLocationState } from '../remediation/RemediationPage';
import { MasteryBars } from './MasteryBars';

/**
 * The student's own mastery per skill in a class (STAT-04, UI-08), with
 * "Review my gaps" (REM-01) and links to previous reviews.
 *
 * @param props.classId - Class identifier.
 */
export function MyProgressPanel({ classId }: { classId: number }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const loadStats = useCallback(() => fetchMyStats(classId), [classId]);
  const loadReviews = useCallback(() => fetchRemediations(classId), [classId]);
  const stats = useAsync(loadStats);
  const reviews = useAsync(loadReviews);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const hasGaps = stats.data?.skills.some((skill) => skill.level !== 'mastered') ?? false;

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
      <ErrorMessage error={stats.error ?? reviews.error ?? error} />
      {stats.data?.answered === 0 && <p className="text-slate-500">{t('stats.myEmpty')}</p>}
      {stats.data && stats.data.answered > 0 && <MasteryBars skills={stats.data.skills} />}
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
