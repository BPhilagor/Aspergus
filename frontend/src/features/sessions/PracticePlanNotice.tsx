import { useTranslation } from 'react-i18next';
import type { PracticePlan } from '../../api/types';
import { ApertusBadge } from '../../components/ApertusBadge';
import { SentToModelDetails } from '../../components/SentToModelDetails';

/**
 * Explains why Apertus planned this practice session and what to do next (STAT-05).
 *
 * @param props.plan - The plan the session was created from.
 */
export function PracticePlanNotice({ plan }: { plan: PracticePlan }) {
  const { t } = useTranslation();
  return (
    <section
      aria-live="polite"
      className="flex flex-col gap-2 rounded-2xl bg-sky-50 p-5 ring-1 ring-sky-200"
    >
      <h2 className="font-semibold">🎯 {t('practice.noticeTitle')}</h2>
      <p className="whitespace-pre-line">{plan.rationale}</p>
      <p className="text-sm text-slate-600">{t('practice.nextStep')}</p>
      <ApertusBadge model={plan.model} />
      <SentToModelDetails messages={plan.sent_to_model} />
    </section>
  );
}
