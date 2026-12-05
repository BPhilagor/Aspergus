import { useState, type FormEvent, type InputHTMLAttributes } from 'react';
import { Button } from '../../components/Button';
import { ErrorMessage } from '../../components/ErrorMessage';
import { FormField } from '../../components/FormField';
import { AssistedNotice } from '../assistant/AssistantDock';
import type { SharedFormId } from '../assistant/formCatalog';
import { useSharedForm } from '../assistant/useSharedForm';

/** Props of `SingleFieldForm`. */
export interface SingleFieldFormProps {
  /** Shared form identifier, so the assistant can fill the field (AST-04). */
  formId: SharedFormId;
  /** Name of the field in the shared form catalog. */
  fieldName: string;
  title: string;
  label: string;
  submitLabel: string;
  onSubmit: (value: string) => Promise<void>;
  inputProps?: InputHTMLAttributes<HTMLInputElement>;
}

/**
 * Small form with one text field, used to create or join a class; the assistant
 * can fill it too. Clears the field on success and shows a translated error on failure.
 *
 * @param props - Shared form id and field, title, labels, submit handler and input attributes.
 */
export function SingleFieldForm({
  formId,
  fieldName,
  title,
  label,
  submitLabel,
  onSubmit,
  inputProps,
}: SingleFieldFormProps) {
  const form = useSharedForm<Record<string, string>>(formId, { [fieldName]: '' });
  const value = form.values[fieldName] ?? '';
  const [error, setError] = useState<unknown>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await onSubmit(value.trim());
      form.reset({ [fieldName]: '' });
    } catch (caught) {
      setError(caught);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
      <h2 className="mb-4 text-lg font-semibold">{title}</h2>
      <form onSubmit={(event) => void handleSubmit(event)} className="flex flex-col gap-3">
        <FormField
          label={label}
          required
          value={value}
          onChange={(event) => form.setValue(fieldName, event.target.value)}
          assisted={form.assisted.has(fieldName)}
          {...inputProps}
        />
        <AssistedNotice count={form.assisted.size} />
        <ErrorMessage error={error} />
        <Button type="submit" disabled={submitting || value.trim() === ''}>
          {submitLabel}
        </Button>
      </form>
    </section>
  );
}
