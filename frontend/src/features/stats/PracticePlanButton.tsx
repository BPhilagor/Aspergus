import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router';
import { planPracticeSession } from '../../api/stats';
import { ErrorMessage } from '../../components/ErrorMessage';
import { LlmActivity } from '../../components/LlmActivity';
import { sessionEditorPath } from '../../lib/constants';
import { practicePlanState } from '../sessions/practicePlanState';

/**
 * Asks Apertus to plan a practice session from the results shown on the dashboard,
 * then opens the draft session with the generator filled in (STAT-05). The teacher
 * checks the plan and starts the generation.
 *
 * @param props.classId - Class identifier.
 * @param props.sessionId - Session the dashboard shows, or `null` for the latest answered.
 */
export function PracticePlanButton({
  classId,
  sessionId,
}: {
  classId: number;
  sessionId: number | null;
}) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function plan() {
    setPending(true);
    setError(null);
    try {
      const planned = await planPracticeSession(classId, sessionId);
      await navigate(sessionEditorPath(planned.session_id), { state: practicePlanState(planned) });
    } catch (caught) {
      setError(caught);
      setPending(false);
    }
  }

  return (
    <div className="flex flex-col gap-2 border-t border-slate-200 pt-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600">{t('practice.intro')}</p>
        <button
          type="button"
          disabled={pending}
          onClick={() => void plan()}
          className="rounded-lg border-2 border-accent px-4 py-2 text-sm font-medium text-accent transition-colors hover:bg-accent hover:text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:opacity-50"
        >
          🎯 {t(pending ? 'practice.pending' : 'practice.create')}
        </button>
      </div>
      {pending && <LlmActivity label={t('practice.pending')} />}
      <ErrorMessage error={error} />
    </div>
  );
}
