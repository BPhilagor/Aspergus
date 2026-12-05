import { useId, useState, type ChangeEvent } from 'react';
import { useTranslation } from 'react-i18next';
import type { Language } from '../../api/types';
import { Button } from '../../components/Button';
import { ErrorMessage } from '../../components/ErrorMessage';
import { parseTemplateFile, TemplateFileError } from '../../lib/templateFile';
import { exampleTemplate, JSON_INDENT } from './exampleTemplate';
import { SimpleExerciseForm } from './SimpleExerciseForm';
import { FILE_BUTTON_CLASSES } from '../../components/fileButton';

/** Props of `TemplateEditor`. */
export interface TemplateEditorProps {
  language: Language;
  onAdd: (templates: unknown[]) => Promise<void>;
}

/**
 * Adds exercises with a simple form or by editing JSON (SES-02), or by importing
 * a `.json` file (SES-03).
 * Backend validation errors are listed field by field. Rendered without a
 * card: the parent provides the frame.
 *
 * @param props - Session language (for the example) and the add handler.
 */
export function TemplateEditor({ language, onAdd }: TemplateEditorProps) {
  const { t } = useTranslation();
  const editorId = useId();
  const [text, setText] = useState(() =>
    JSON.stringify(exampleTemplate(language), null, JSON_INDENT),
  );
  const [error, setError] = useState<unknown>(null);
  const [fileError, setFileError] = useState<TemplateFileError | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [mode, setMode] = useState<'form' | 'json'>('form');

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
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-3">
        <div role="group" aria-label={t('editor.mode')} className="flex gap-2 text-sm">
          {(['form', 'json'] as const).map((value) => (
            <button
              key={value}
              type="button"
              aria-pressed={mode === value}
              onClick={() => setMode(value)}
              className={`rounded-lg px-3 py-1 ${mode === value ? 'bg-accent text-white' : 'bg-slate-100'}`}
            >
              {t(`editor.modes.${value}`)}
            </button>
          ))}
        </div>
      </div>
      {mode === 'form' ? (
        <SimpleExerciseForm language={language} onAdd={onAdd} />
      ) : (
        <>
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
            <label className={FILE_BUTTON_CLASSES}>
              📂 {t('editor.importFile')}
              <input
                type="file"
                accept="application/json,.json"
                className="sr-only"
                onChange={(event) => void handleFile(event)}
              />
            </label>
          </div>
        </>
      )}
    </div>
  );
}
