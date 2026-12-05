import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { diagnoseClass } from '../../api/stats';
import type { Diagnosis } from '../../api/types';
import { ApertusBadge } from '../../components/ApertusBadge';
import { Button } from '../../components/Button';
import { ErrorMessage } from '../../components/ErrorMessage';
import { LlmActivity } from '../../components/LlmActivity';
import { SentToModelDetails } from '../../components/SentToModelDetails';
import { PracticePlanButton } from './PracticePlanButton';

/**
 * On-demand summary of class gaps written by Apertus from the statistics of the
 * session shown on the dashboard (STAT-03, D-67). Give it a `key` per session so a
 * summary of another session is never left on screen.
 *
 * @param props.classId - Class identifier.
 * @param props.sessionId - Session to analyse, or `null` for the one answered most recently.
 */
export function DiagnosisCard({
  classId,
  sessionId,
}: {
  classId: number;
  sessionId: number | null;
}) {
  const { t } = useTranslation();
  const [diagnosis, setDiagnosis] = useState<Diagnosis | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function run() {
    setPending(true);
    setError(null);
    try {
      setDiagnosis(await diagnoseClass(classId, sessionId));
    } catch (caught) {
      setError(caught);
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="flex flex-col gap-3 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold">✨ {t('diagnosis.title')}</h2>
        <Button type="button" disabled={pending} onClick={() => void run()}>
          {t(pending ? 'diagnosis.pending' : diagnosis ? 'diagnosis.refresh' : 'diagnosis.run')}
        </Button>
      </div>
      {!diagnosis && !pending && <p className="text-sm text-slate-500">{t('diagnosis.intro')}</p>}
      {pending && <LlmActivity label={t('diagnosis.pending')} />}
      <ErrorMessage error={error} />
      {diagnosis && (
        <div aria-live="polite" className="flex flex-col gap-2">
          <p className="whitespace-pre-line">{diagnosis.summary}</p>
          <ApertusBadge model={diagnosis.model} />
          <SentToModelDetails messages={diagnosis.sent_to_model} />
        </div>
      )}
      <PracticePlanButton classId={classId} sessionId={sessionId} />
    </section>
  );
}
