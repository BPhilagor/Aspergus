import { useCallback } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useLocation } from 'react-router';
import { fetchRemediation } from '../../api/remediation';
import type { SentMessage } from '../../api/types';
import { ApertusBadge } from '../../components/ApertusBadge';
import { ErrorMessage } from '../../components/ErrorMessage';
import { SentToModelDetails } from '../../components/SentToModelDetails';
import { sessionPath, sessionPlayerPath } from '../../lib/constants';
import { useAsync } from '../../lib/useAsync';
import { useNumericParam } from '../../lib/useNumericParam';
import { RichText } from '../../components/RichText';
import { stripCitationMarkers } from '../tutor/citations';
import { SourceDetails } from '../tutor/SourceDetails';

/** Navigation state set when a review was just created: the sanitized payload (PRIV-03). */
export interface ReviewLocationState {
  sent: SentMessage[];
}

/** A student's review: theory reminder with sources, then targeted practice (REM-01..03). */
export function RemediationPage() {
  const { t } = useTranslation();
  const remediationId = useNumericParam('remediationId');
  const load = useCallback(() => fetchRemediation(remediationId), [remediationId]);
  const { data: review, error } = useAsync(load);
  const sent = (useLocation().state as ReviewLocationState | null)?.sent ?? [];

  if (!review) {
    return error ? <ErrorMessage error={error} /> : <p>{t('common.loading')}</p>;
  }
  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6">
      <header>
        <Link to={sessionPath(review.source_session_id)} className="text-sm text-accent underline">
          ← {t('remediation.backToSession')}
        </Link>
        <h1 className="text-2xl font-bold">{t('remediation.title')}</h1>
        <ul className="mt-2 flex flex-wrap gap-2">
          {review.skills.map((skill) => (
            <li key={skill} className="rounded-full bg-amber-100 px-3 py-1 font-mono text-sm">
              {skill}
            </li>
          ))}
        </ul>
      </header>
      <section className="flex flex-col gap-3 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
        <h2 className="text-lg font-semibold">📘 {t('remediation.reminder')}</h2>
        {review.reminder ? (
          <>
            <RichText text={stripCitationMarkers(review.reminder)} />
            {review.sources.map((source) => (
              <SourceDetails key={source.citation} label={source.citation} source={source} />
            ))}
            {review.model && <ApertusBadge model={review.model} />}
            {sent.length > 0 && <SentToModelDetails messages={sent} />}
          </>
        ) : (
          <p className="text-slate-500">{t('remediation.noReminder')}</p>
        )}
      </section>
      <Link
        to={sessionPlayerPath(review.session_id)}
        className="self-start rounded-lg bg-accent px-5 py-3 font-medium text-white hover:bg-accent-dark"
      >
        {t('remediation.practise', { count: review.exercise_count })} →
      </Link>
    </div>
  );
}
