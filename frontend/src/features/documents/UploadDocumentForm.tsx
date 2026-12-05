import { useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { Button } from '../../components/Button';
import { ErrorMessage } from '../../components/ErrorMessage';
import { FormField } from '../../components/FormField';
import { FILE_BUTTON_CLASSES } from '../../components/fileButton';

/** File types offered by the file picker; the backend checks the content. */
const ACCEPTED_TYPES = '.pdf,.md,.markdown,.txt,application/pdf,text/markdown,text/plain';

/**
 * Upload form for a course document (DOC-01).
 *
 * @param props.onUpload - Called with the file and optional title.
 */
export function UploadDocumentForm({
  onUpload,
}: {
  onUpload: (file: File, title: string) => Promise<void>;
}) {
  const { t } = useTranslation();
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState('');
  const [error, setError] = useState<unknown>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file) return;
    const form = event.currentTarget;
    setSubmitting(true);
    setError(null);
    try {
      await onUpload(file, title.trim());
      setFile(null);
      setTitle('');
      form.reset();
    } catch (caught) {
      setError(caught);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={(event) => void handleSubmit(event)} className="flex flex-col gap-3">
      <fieldset className="flex flex-col gap-2 rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 p-4">
        <legend className="px-1 text-sm font-medium text-slate-700">
          {t('documents.fileLabel')}
        </legend>
        <div className="flex flex-wrap items-center gap-3">
          <label className={FILE_BUTTON_CLASSES}>
            📂 {t('documents.chooseFile')}
            <input
              type="file"
              accept={ACCEPTED_TYPES}
              onChange={(event) => setFile(event.target.files?.[0] ?? null)}
              className="sr-only"
            />
          </label>
          <span className="truncate text-sm text-slate-600" aria-live="polite">
            {file?.name ?? t('documents.noFile')}
          </span>
        </div>
      </fieldset>
      <FormField
        label={t('documents.titleLabel')}
        value={title}
        onChange={(event) => setTitle(event.target.value)}
      />
      <ErrorMessage error={error} />
      <Button type="submit" disabled={!file || submitting}>
        {t(submitting ? 'documents.uploading' : 'documents.upload')}
      </Button>
    </form>
  );
}
