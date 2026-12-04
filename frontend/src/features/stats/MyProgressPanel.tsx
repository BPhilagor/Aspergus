import { useCallback } from 'react';
import { useTranslation } from 'react-i18next';
import { fetchMyStats } from '../../api/stats';
import { ErrorMessage } from '../../components/ErrorMessage';
import { useAsync } from '../../lib/useAsync';
import { MasteryBars } from './MasteryBars';

/**
 * The student's own mastery per skill in a class (STAT-04, UI-08).
 *
 * @param props.classId - Class identifier.
 */
export function MyProgressPanel({ classId }: { classId: number }) {
  const { t } = useTranslation();
  const load = useCallback(() => fetchMyStats(classId), [classId]);
  const stats = useAsync(load);
  return (
    <section className="flex flex-col gap-3 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
      <h2 className="text-lg font-semibold">{t('stats.myProgress')}</h2>
      <ErrorMessage error={stats.error} />
      {stats.data?.answered === 0 && <p className="text-slate-500">{t('stats.myEmpty')}</p>}
      {stats.data && stats.data.answered > 0 && <MasteryBars skills={stats.data.skills} />}
    </section>
  );
}
