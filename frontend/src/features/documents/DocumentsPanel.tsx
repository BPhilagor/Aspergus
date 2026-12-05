import { Link } from 'react-router';
import { documentPath } from '../../lib/constants';
import { useCallback, useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  deleteDocument,
  documentFileUrl,
  fetchDocuments,
  uploadDocument,
} from '../../api/documents';
import { ErrorMessage } from '../../components/ErrorMessage';
import { useAsync } from '../../lib/useAsync';
import { UploadDocumentForm } from './UploadDocumentForm';

/**
 * Course documents of a session: list for everyone, upload and delete for the teacher (UI-04).
 *
 * @param props.sessionId - Session identifier.
 * @param props.isTeacher - Whether the viewer is the class teacher.
 */
export function DocumentsPanel({
  sessionId,
  isTeacher,
}: {
  sessionId: number;
  isTeacher: boolean;
}) {
  const { t } = useTranslation();
  const load = useCallback(() => fetchDocuments(sessionId), [sessionId]);
  const documents = useAsync(load);
  const [actionError, setActionError] = useState<unknown>(null);

  async function handleUpload(file: File, title: string) {
    await uploadDocument(sessionId, file, title || undefined);
    await documents.reload();
  }

  async function handleDelete(documentId: number) {
    setActionError(null);
    try {
      await deleteDocument(documentId);
      await documents.reload();
    } catch (caught) {
      setActionError(caught);
    }
  }

  return (
    <section className="flex flex-col gap-3 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
      <h2 className="text-lg font-semibold">{t('documents.title')}</h2>
      <ErrorMessage error={documents.error ?? actionError} />
      {documents.data?.length === 0 && (
        <p className="text-sm text-slate-500">{t('documents.empty')}</p>
      )}
      <ul className="flex flex-col gap-2">
        {documents.data?.map((document) => (
          <li key={document.id} className="flex items-center justify-between gap-2 text-sm">
            {isTeacher ? (
              <a
                href={documentFileUrl(document.id)}
                target="_blank"
                rel="noopener noreferrer"
                className="truncate text-accent underline"
              >
                📄 {document.title}
              </a>
            ) : (
              <Link to={documentPath(document.id)} className="truncate text-accent underline">
                📄 {document.title}
              </Link>
            )}
            {isTeacher && (
              <button
                type="button"
                onClick={() => void handleDelete(document.id)}
                className="text-slate-500 underline hover:text-red-700"
              >
                {t('editor.delete')}
              </button>
            )}
          </li>
        ))}
      </ul>
      {isTeacher && <UploadDocumentForm onUpload={handleUpload} />}
    </section>
  );
}
