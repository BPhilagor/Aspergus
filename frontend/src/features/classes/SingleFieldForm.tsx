import { useState, type FormEvent, type InputHTMLAttributes } from 'react';
import { Button } from '../../components/Button';
import { ErrorMessage } from '../../components/ErrorMessage';
import { FormField } from '../../components/FormField';

/** Props of `SingleFieldForm`. */
export interface SingleFieldFormProps {
  title: string;
  label: string;
  submitLabel: string;
  onSubmit: (value: string) => Promise<void>;
  inputProps?: InputHTMLAttributes<HTMLInputElement>;
}

/**
 * Small form with one text field, used to create or join a class.
 * Clears the field on success and shows a translated error on failure.
 *
 * @param props - Title, labels, submit handler and extra input attributes.
 */
export function SingleFieldForm({
  title,
  label,
  submitLabel,
  onSubmit,
  inputProps,
}: SingleFieldFormProps) {
  const [value, setValue] = useState('');
  const [error, setError] = useState<unknown>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await onSubmit(value.trim());
      setValue('');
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
          onChange={(event) => setValue(event.target.value)}
          {...inputProps}
        />
        <ErrorMessage error={error} />
        <Button type="submit" disabled={submitting || value.trim() === ''}>
          {submitLabel}
        </Button>
      </form>
    </section>
  );
}
