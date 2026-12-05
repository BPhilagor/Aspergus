import { useTranslation } from 'react-i18next';
import type { SessionProgress } from '../../api/types';
import { MasteryBars } from './MasteryBars';
import { MasteryChart } from './MasteryChart';

/**
 * The student's own mastery per skill in one session and the reviews started
 * from it (STAT-04, UI-08), with its evolution stage after stage (D-59).
 *
 * @param props.progress - The student's progress in the session.
 */
export function MyProgressPanel({ progress }: { progress: SessionProgress }) {
  const { t } = useTranslation();
  const empty = progress.answered === 0;
  return (
    <section className="flex min-w-0 flex-col gap-4 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
      <h2 className="text-lg font-semibold">{t('stats.myProgress')}</h2>
      {empty ? (
        <p className="text-slate-500">{t('stats.myEmpty')}</p>
      ) : (
        <>
          <MasteryBars skills={progress.skills} />
          <p className="text-xs text-slate-500">{t('stats.sessionLegend')}</p>
          <h3 className="font-medium text-slate-700">{t('stats.evolution')}</h3>
          <MasteryChart stages={progress.stages} evolution={progress.evolution} />
        </>
      )}
    </section>
  );
}
