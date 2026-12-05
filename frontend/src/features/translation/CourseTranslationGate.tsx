import { Fragment, useCallback, type ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { fetchSessionTranslation, translateSession } from '../../api/translation';
import { useUserLanguage } from '../auth/authContext';
import { TranslatedNote, TranslationInProgress } from './TranslationNotice';
import { useCourseTranslation } from './useCourseTranslation';

/** Props of `CourseTranslationGate`. */
export interface CourseTranslationGateProps {
  sessionId: number;
  /** The course, rendered once its texts are in the student's language. */
  children: ReactNode;
}

/**
 * Shows a session in the student's language: on the first opening in that language,
 * Apertus translates it while a notice explains the wait; the page loads after,
 * already translated. If the status or the translation fails, the original is shown.
 *
 * @param props - Session and page content.
 */
export function CourseTranslationGate({ sessionId, children }: CourseTranslationGateProps) {
  const { t } = useTranslation();
  const language = useUserLanguage();
  const load = useCallback(() => fetchSessionTranslation(sessionId), [sessionId]);
  const translate = useCallback(() => translateSession(sessionId), [sessionId]);
  const { data, translating, error } = useCourseTranslation(load, translate, language);

  if (translating && data) return <TranslationInProgress status={data} />;
  if (!data && !error) return <p className="text-slate-500">{t('common.loading')}</p>;
  return (
    <div className="flex flex-col gap-3">
      {data && <TranslatedNote status={data} />}
      <Fragment key={language}>{children}</Fragment>
    </div>
  );
}
