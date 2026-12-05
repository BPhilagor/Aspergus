import { useId, type InputHTMLAttributes } from 'react';
import { assistedClasses } from '../features/assistant/assisted';

/** Props of `FormField`: a label plus every native input attribute. */
export interface FormFieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  hint?: string;
  /** The assistant filled the value and the user did not edit it since (AST-04). */
  assisted?: boolean;
}

/**
 * Labelled text input with an optional hint, accessible by default.
 *
 * @param props - Label, optional hint, assisted flag and native input attributes.
 */
export function FormField({ label, hint, assisted = false, ...inputProps }: FormFieldProps) {
  const id = useId();
  const hintId = `${id}-hint`;
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-sm font-medium text-slate-700">
        {label}
      </label>
      <input
        id={id}
        aria-describedby={hint ? hintId : undefined}
        className={`rounded-lg border border-slate-300 px-3 py-2 outline-none focus:border-accent focus:ring-2 focus:ring-accent/30 ${assistedClasses(assisted)}`}
        {...inputProps}
      />
      {hint && (
        <p id={hintId} className="text-xs text-slate-500">
          {hint}
        </p>
      )}
    </div>
  );
}
