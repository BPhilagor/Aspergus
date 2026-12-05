import { useCallback } from 'react';
import { useTranslation } from 'react-i18next';
import { documentFileUrl } from '../../api/documents';
import { fetchDocumentText, translateDocument } from '../../api/translation';
import { ErrorMessage } from '../../components/ErrorMessage';
import { RichText } from '../../components/RichText';
import { useNumericParam } from '../../lib/useNumericParam';
import { useUserLanguage } from '../auth/authContext';
import { TranslatedNote, TranslationInProgress } from '../translation/TranslationNotice';
import { useCourseTranslation } from '../translation/useCourseTranslation';

/**
 * Reads a course document as text, in the student's language: on the first
 * opening in that language Apertus translates it, with a notice explaining the
 * wait (D-66). The original file stays one click away.
 */
export function DocumentReaderPage() {
  const { t } = useTranslation();
  const documentId = useNumericParam('documentId');
  const language = useUserLanguage();
  const load = useCallback(() => fetchDocumentText(documentId), [documentId]);
  const translate = useCallback(() => translateDocument(documentId), [documentId]);
  const { data, translating, error } = useCourseTranslation(load, translate, language);

  if (translating && data) return <TranslationInProgress status={data} />;
  if (!data) {
    return error ? (
      <ErrorMessage error={error} />
    ) : (
      <p className="text-slate-500">{t('common.loading')}</p>
    );
  }
  return (
    <article className="mx-auto flex max-w-3xl flex-col gap-4 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
      <header className="flex flex-wrap items-baseline justify-between gap-2">
        <h1 className="text-xl font-semibold">{data.title}</h1>
        <a
          href={documentFileUrl(documentId)}
          target="_blank"
          rel="noopener noreferrer"
          className="text-sm text-accent underline"
        >
          {t('translation.original')}
        </a>
      </header>
      <TranslatedNote status={data} />
      {data.chunks.length === 0 && <p className="text-slate-500">{t('documents.noText')}</p>}
      {data.chunks.map((chunk) => (
        <section key={chunk.index} id={chunk.citation}>
          <RichText text={chunk.text} />
        </section>
      ))}
    </article>
  );
}
