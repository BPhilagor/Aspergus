import { useCallback, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useNavigate } from 'react-router';
import { fetchRemediations, startRemediation } from '../../api/remediation';
import type { SkillStat } from '../../api/types';
import { Button } from '../../components/Button';
import { ErrorMessage } from '../../components/ErrorMessage';
import { LlmActivity } from '../../components/LlmActivity';
import { reviewPath } from '../../lib/constants';
import { useAsync } from '../../lib/useAsync';
import { gapSkills } from './gaps';
import type { ReviewLocationState } from './RemediationPage';

interface SkillChoiceProps {
  skills: string[];
  selected: Set<string>;
  onToggle: (skill: string) => void;
}

/** Checkboxes of the skills to review. */
function SkillChoice({ skills, selected, onToggle }: SkillChoiceProps) {
  const { t } = useTranslation();
  return (
    <fieldset className="flex flex-col gap-1">
      <legend className="mb-1 text-sm text-slate-600">{t('remediation.chooseSkills')}</legend>
      {skills.map((skill) => (
        <label key={skill} className="flex min-w-0 items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={selected.has(skill)}
            onChange={() => onToggle(skill)}
            className="accent-accent"
          />
          <span className="font-mono wrap-anywhere">{skill}</span>
        </label>
      ))}
    </fieldset>
  );
}

/** Links to the reviews already started from the session. */
function PreviousReviews({ sessionId }: { sessionId: number }) {
  const { t } = useTranslation();
  const load = useCallback(() => fetchRemediations(sessionId), [sessionId]);
  const reviews = useAsync(load);
  if (!reviews.data?.length) return <ErrorMessage error={reviews.error} />;
  return (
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
  );
}

/**
 * "Review my gaps" for one session (REM-01): the student picks the skills to
 * review among those not mastered; the button is disabled when every skill is
 * mastered or none is selected.
 *
 * @param props.sessionId - Class session the review starts from.
 * @param props.skills - The student's results in that session.
 */
export function ReviewGapsPanel({ sessionId, skills }: { sessionId: number; skills: SkillStat[] }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const gaps = gapSkills(skills);
  const [selected, setSelected] = useState<Set<string>>(() => new Set(gaps));
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const chosen = gaps.filter((skill) => selected.has(skill));

  function toggle(skill: string) {
    setSelected((current) => {
      const next = new Set(current);
      if (!next.delete(skill)) next.add(skill);
      return next;
    });
  }

  async function review() {
    setPending(true);
    setError(null);
    try {
      const created = await startRemediation(sessionId, chosen);
      const state: ReviewLocationState = { sent: created.sent_to_model };
      await navigate(reviewPath(created.id), { state });
    } catch (caught) {
      setError(caught);
      setPending(false);
    }
  }

  return (
    <section className="flex min-w-0 flex-col gap-3 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
      <h2 className="text-lg font-semibold">{t('remediation.start')}</h2>
      {gaps.length > 0 ? (
        <SkillChoice skills={gaps} selected={selected} onToggle={toggle} />
      ) : (
        <p className="text-sm text-slate-500">
          {t(skills.length ? 'remediation.allMastered' : 'remediation.nothingYet')}
        </p>
      )}
      <ErrorMessage error={error} />
      <Button
        type="button"
        disabled={pending || chosen.length === 0}
        onClick={() => void review()}
        className="disabled:cursor-not-allowed disabled:bg-slate-400"
      >
        {t(pending ? 'remediation.pending' : 'remediation.start')}
      </Button>
      {pending && <LlmActivity label={t('remediation.pending')} />}
      <PreviousReviews sessionId={sessionId} />
    </section>
  );
}
