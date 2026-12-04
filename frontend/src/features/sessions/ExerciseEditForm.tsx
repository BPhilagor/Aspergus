import { useId, useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { ExerciseTemplate } from '../../api/types';
import { Button } from '../../components/Button';
import { ErrorMessage } from '../../components/ErrorMessage';
import { parseTemplateFile, TemplateFileError } from '../../lib/templateFile';
import { JSON_INDENT } from './exampleTemplate';

/** Props of `ExerciseEditForm`. */
export interface ExerciseEditFormProps {
  template: ExerciseTemplate;
  onSave: (template: unknown) => Promise<void>;
  onCancel: () => void;
}

/**
 * JSON editor of one existing exercise. Saving validates the exercise; for a
 * generated one, the edit becomes the correction in the open dataset (FB-02).
 *
 * @param props - Current template, save and cancel handlers.
 */
export function ExerciseEditForm({ template, onSave, onCancel }: ExerciseEditFormProps) {
  const { t } = useTranslation();
  const editorId = useId();
  const [text, setText] = useState(() => JSON.stringify(template, null, JSON_INDENT));
  const [error, setError] = useState<unknown>(null);
  const [fileError, setFileError] = useState<TemplateFileError | null>(null);
  const [saving, setSaving] = useState(false);

  async function save() {
    setError(null);
    setFileError(null);
    setSaving(true);
    try {
      const [parsed] = parseTemplateFile(text);
      await onSave(parsed);
    } catch (caught) {
      if (caught instanceof TemplateFileError) setFileError(caught);
      else setError(caught);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="flex flex-col gap-2">
      <label htmlFor={editorId} className="text-sm text-slate-600">
        {t('editor.editLabel')}
      </label>
      <textarea
        id={editorId}
        value={text}
        onChange={(event) => setText(event.target.value)}
        rows={12}
        spellCheck={false}
        className="rounded-lg border border-slate-300 p-3 font-mono text-xs"
      />
      {fileError && (
        <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
          {t(`editor.fileError.${fileError.reason}`)}
        </p>
      )}
      <ErrorMessage error={error} />
      <div className="flex gap-3">
        <Button type="button" disabled={saving} onClick={() => void save()}>
          {t('editor.save')}
        </Button>
        <button type="button" onClick={onCancel} className="text-sm text-slate-600 underline">
          {t('editor.cancel')}
        </button>
      </div>
    </div>
  );
}
