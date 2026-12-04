import { useId, useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import type { ExerciseType, Language } from '../../api/types';
import { Button } from '../../components/Button';
import { ErrorMessage } from '../../components/ErrorMessage';
import { FormField } from '../../components/FormField';
import { MAX_DIFFICULTY, MIN_DIFFICULTY } from '../generation/constants';
import {
  buildTemplate,
  draftErrors,
  emptyDraft,
  MAX_FORM_OPTIONS,
  MIN_FORM_OPTIONS,
  type DraftError,
  type ExerciseDraft,
} from './simpleTemplate';

/** Rows of the multi-line fields. */
const TEXT_ROWS = 2;

/** Exercise types offered by the form. */
const FORM_TYPES: readonly ExerciseType[] = ['numeric', 'mcq', 'short_text'];

/** Props of `SimpleExerciseForm`. */
export interface SimpleExerciseFormProps {
  language: Language;
  onAdd: (templates: unknown[]) => Promise<void>;
}

/** Updates one or more fields of the draft. */
type Patch = (changes: Partial<ExerciseDraft>) => void;

/**
 * Form to add one fixed exercise without writing JSON (SES-02). Random
 * parameters stay available in the JSON editor.
 *
 * @param props - Session language and the add handler.
 */
export function SimpleExerciseForm({ language, onAdd }: SimpleExerciseFormProps) {
  const { t } = useTranslation();
  const [draft, setDraft] = useState<ExerciseDraft>(emptyDraft);
  const [problems, setProblems] = useState<DraftError[]>([]);
  const [error, setError] = useState<unknown>(null);
  const [submitting, setSubmitting] = useState(false);
  const patch: Patch = (changes) => setDraft((current) => ({ ...current, ...changes }));

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const found = draftErrors(draft);
    setProblems(found);
    setError(null);
    if (found.length) return;
    setSubmitting(true);
    try {
      await onAdd([buildTemplate(draft, language)]);
      setDraft(emptyDraft());
    } catch (caught) {
      setError(caught);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={(event) => void handleSubmit(event)} className="flex flex-col gap-3">
      <TypeChoice draft={draft} patch={patch} />
      <div className="grid gap-3 sm:grid-cols-2">
        <FormField
          label={t('editor.form.skill')}
          hint={t('editor.form.skillHint')}
          required
          value={draft.skill}
          onChange={(event) => patch({ skill: event.target.value })}
        />
        <FormField
          label={t('editor.form.difficulty')}
          type="number"
          min={MIN_DIFFICULTY}
          max={MAX_DIFFICULTY}
          required
          value={draft.difficulty}
          onChange={(event) => patch({ difficulty: Number(event.target.value) })}
        />
      </div>
      <TextArea
        label={t('editor.form.prompt')}
        value={draft.prompt}
        onChange={(prompt) => patch({ prompt })}
        required
      />
      {draft.type === 'numeric' && <NumericFields draft={draft} patch={patch} />}
      {draft.type === 'mcq' && <OptionFields draft={draft} patch={patch} />}
      {draft.type === 'short_text' && <AcceptedFields draft={draft} patch={patch} />}
      <TextArea
        label={t('editor.form.hints')}
        value={draft.hints}
        onChange={(hints) => patch({ hints })}
      />
      <TextArea
        label={t('editor.form.explanation')}
        value={draft.explanation}
        onChange={(explanation) => patch({ explanation })}
        required
      />
      {problems.map((problem) => (
        <p
          key={problem}
          role="alert"
          className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700"
        >
          {t(`editor.form.errors.${problem}`)}
        </p>
      ))}
      <ErrorMessage error={error} />
      <Button type="submit" disabled={submitting} className="self-start">
        {t('editor.add')}
      </Button>
    </form>
  );
}

/**
 * Numeric or multiple-choice switch.
 *
 * @param props - Draft and its updater.
 */
function TypeChoice({ draft, patch }: { draft: ExerciseDraft; patch: Patch }) {
  const { t } = useTranslation();
  return (
    <fieldset className="flex gap-4 text-sm">
      <legend className="mb-1 font-medium text-slate-700">{t('editor.form.type')}</legend>
      {FORM_TYPES.map((type) => (
        <label key={type} className="flex items-center gap-2">
          <input
            type="radio"
            name="exercise-type"
            checked={draft.type === type}
            onChange={() => patch({ type })}
          />
          {t(`editor.type.${type}`)}
        </label>
      ))}
    </fieldset>
  );
}

/**
 * Answer, tolerance and unit of a numeric exercise.
 *
 * @param props - Draft and its updater.
 */
function NumericFields({ draft, patch }: { draft: ExerciseDraft; patch: Patch }) {
  const { t } = useTranslation();
  return (
    <div className="grid gap-3 sm:grid-cols-3">
      <FormField
        label={t('editor.form.answer')}
        hint={t('player.numericHint')}
        inputMode="decimal"
        required
        value={draft.answer}
        onChange={(event) => patch({ answer: event.target.value })}
      />
      <FormField
        label={t('editor.form.tolerance')}
        inputMode="decimal"
        value={draft.tolerance}
        onChange={(event) => patch({ tolerance: event.target.value })}
      />
      <FormField
        label={t('editor.form.unit')}
        value={draft.unit}
        onChange={(event) => patch({ unit: event.target.value })}
      />
    </div>
  );
}

/**
 * Choices of a multiple-choice exercise: text, correct choice and the
 * misconception a wrong choice reveals.
 *
 * @param props - Draft and its updater.
 */
function OptionFields({ draft, patch }: { draft: ExerciseDraft; patch: Patch }) {
  const { t } = useTranslation();
  const setOption = (index: number, changes: Partial<ExerciseDraft['options'][number]>) =>
    patch({
      options: draft.options.map((option, i) => (i === index ? { ...option, ...changes } : option)),
    });
  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="mb-1 text-sm font-medium text-slate-700">
        {t('editor.form.options')}
      </legend>
      {draft.options.map((option, index) => (
        <div key={index} className="flex flex-wrap items-end gap-2">
          <label className="flex items-center gap-1 pb-2 text-sm">
            <input
              type="radio"
              name="correct-option"
              checked={draft.correctIndex === index}
              onChange={() => patch({ correctIndex: index })}
            />
            {t('editor.form.correct')}
          </label>
          <FormField
            label={t('editor.form.option', { number: index + 1 })}
            value={option.text}
            onChange={(event) => setOption(index, { text: event.target.value })}
          />
          {draft.correctIndex !== index && (
            <FormField
              label={t('editor.form.misconception')}
              value={option.misconception}
              onChange={(event) => setOption(index, { misconception: event.target.value })}
            />
          )}
        </div>
      ))}
      <div className="flex gap-4 text-sm">
        {draft.options.length < MAX_FORM_OPTIONS && (
          <button
            type="button"
            className="text-accent underline"
            onClick={() => patch({ options: [...draft.options, { text: '', misconception: '' }] })}
          >
            {t('editor.form.addOption')}
          </button>
        )}
        {draft.options.length > MIN_FORM_OPTIONS && (
          <button
            type="button"
            className="text-slate-600 underline"
            onClick={() =>
              patch({
                options: draft.options.slice(0, -1),
                correctIndex: Math.min(draft.correctIndex, draft.options.length - 2),
              })
            }
          >
            {t('editor.form.removeOption')}
          </button>
        )}
      </div>
    </fieldset>
  );
}

/**
 * Accepted answers of a short-text exercise, checked by code (FMT-02).
 *
 * @param props - Draft and its updater.
 */
function AcceptedFields({ draft, patch }: { draft: ExerciseDraft; patch: Patch }) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-2">
      <TextArea
        label={t('editor.form.accepted')}
        value={draft.accepted}
        onChange={(accepted) => patch({ accepted })}
        required
      />
      <label className="flex items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={draft.caseSensitive}
          onChange={(event) => patch({ caseSensitive: event.target.checked })}
        />
        {t('editor.form.caseSensitive')}
      </label>
    </div>
  );
}

/** Props of `TextArea`. */
interface TextAreaProps {
  label: string;
  value: string;
  onChange: (value: string) => void;
  required?: boolean;
}

/**
 * Labelled multi-line text field.
 *
 * @param props - Label, value, change handler and required flag.
 */
function TextArea({ label, value, onChange, required }: TextAreaProps) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-sm font-medium text-slate-700">
        {label}
      </label>
      <textarea
        id={id}
        rows={TEXT_ROWS}
        required={required}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="rounded-lg border border-slate-300 px-3 py-2"
      />
    </div>
  );
}
