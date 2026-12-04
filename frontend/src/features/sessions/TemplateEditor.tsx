import { useId, useState, type ChangeEvent } from 'react';
import { useTranslation } from 'react-i18next';
import type { Language } from '../../api/types';
import { Button } from '../../components/Button';
import { ErrorMessage } from '../../components/ErrorMessage';
import { parseTemplateFile, TemplateFileError } from '../../lib/templateFile';
import { exampleTemplate, JSON_INDENT } from './exampleTemplate';

/** Props of `TemplateEditor`. */
export interface TemplateEditorProps {
  language: Language;
  onAdd: (templates: unknown[]) => Promise<void>;
}

/**
 * Adds exercises by editing JSON (SES-02) or importing a `.json` file (SES-03).
 * Backend validation errors are listed field by field.
 *
 * @param props - Session language (for the example) and the add handler.
 */
export function TemplateEditor({ language, onAdd }: TemplateEditorProps) {
  const { t } = useTranslation();
  const editorId = useId();
  const fileId = useId();
  const [text, setText] = useState(() =>
    JSON.stringify(exampleTemplate(language), null, JSON_INDENT),
  );
  const [error, setError] = useState<unknown>(null);
  const [fileError, setFileError] = useState<TemplateFileError | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function submit(source: string): Promise<boolean> {
    setError(null);
    setFileError(null);
    setSubmitting(true);
    try {
      await onAdd(parseTemplateFile(source));
      return true;
    } catch (caught) {
      if (caught instanceof TemplateFileError) setFileError(caught);
      else setError(caught);
      return false;
    } finally {
      setSubmitting(false);
    }
  }

  async function handleFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (file) await submit(await file.text());
  }

  return (
    <section className="flex flex-col gap-3 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
      <h2 className="text-lg font-semibold">{t('editor.addTitle')}</h2>
      <label htmlFor={editorId} className="text-sm text-slate-600">
        {t('editor.jsonLabel')}
      </label>
      <textarea
        id={editorId}
        value={text}
        onChange={(event) => setText(event.target.value)}
        rows={14}
        spellCheck={false}
        className="rounded-lg border border-slate-300 p-3 font-mono text-xs"
      />
      {fileError && (
        <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
          {t(`editor.fileError.${fileError.reason}`)}
        </p>
      )}
      <ErrorMessage error={error} />
      <div className="flex flex-wrap items-center gap-4">
        <Button type="button" disabled={submitting} onClick={() => void submit(text)}>
          {t('editor.add')}
        </Button>
        <label htmlFor={fileId} className="cursor-pointer text-sm text-accent underline">
          {t('editor.importFile')}
        </label>
        <input
          id={fileId}
          type="file"
          accept="application/json,.json"
          className="sr-only"
          onChange={(event) => void handleFile(event)}
        />
      </div>
    </section>
  );
}
