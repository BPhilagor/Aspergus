import { useEffect, useRef, useState } from 'react';
import type { FieldKind, FieldValue, FormFieldSpec } from '../../api/types';
import { useAssistant } from './assistantContext';
import { catalogFields, type SharedFormId } from './formCatalog';
import { acceptedValues, type FormValues } from './formValues';

/** State of a form shared by the user and the assistant. */
export interface SharedForm<T extends FormValues> {
  values: T;
  /** Changes a field as the user types; it is no longer marked as filled by the assistant. */
  setValue: <K extends keyof T & string>(name: K, value: T[K]) => void;
  /** Fields filled by the assistant and not edited since. */
  assisted: ReadonlySet<string>;
  /** Replaces every value, for example after a successful submit. */
  reset: (next: T) => void;
}

const NOTHING_ASSISTED: ReadonlySet<string> = new Set();

/** Options of `useSharedForm`. */
export interface SharedFormOptions<T extends FormValues> {
  /** Fields with dynamic options, if the catalog's are not enough. */
  describe?: (values: T) => FormFieldSpec[];
  /** Submits the form with the given values, for forms the assistant may submit (D-64). */
  onSubmit?: (values: T) => void;
  /** Fields whose initial values were filled by Apertus, shown as such until edited. */
  initialAssisted?: readonly string[];
}

/**
 * Puts the current values in field descriptions.
 *
 * @param fields - Field descriptions.
 * @param values - Current values.
 * @returns The fields with their `value`.
 */
export function withValues(fields: FormFieldSpec[], values: FormValues): FormFieldSpec[] {
  return fields.map((field) => ({ ...field, value: values[field.name] }));
}

/**
 * Merges filled values into the form: number maps are merged key by key, other
 * fields are replaced.
 *
 * @param current - Current values.
 * @param filled - Accepted values filled by the assistant.
 * @param kinds - Kind of each field, by name.
 * @returns The new values.
 */
export function mergeFilled<T extends FormValues>(
  current: T,
  filled: FormValues,
  kinds: Readonly<Record<string, FieldKind>>,
): T {
  const merged: FormValues = { ...current };
  for (const [name, value] of Object.entries(filled)) {
    const previous = merged[name];
    const isMap = kinds[name] === 'number_map' && typeof previous === 'object';
    merged[name] = isMap ? ({ ...previous, ...(value as object) } as FieldValue) : value;
  }
  return merged as T;
}

/**
 * Holds the values of a form that the assistant can also fill (AST-04). The
 * form registers itself while mounted; filled fields are marked until the user
 * edits them. The user submits the form, except submittable forms that the
 * assistant submits when asked (D-64).
 *
 * @param id - Shared form identifier, from `SHARED_FORM_IDS`.
 * @param initial - Initial values, or a function returning them.
 * @param options - Dynamic field description and the submit handler.
 * @returns Values, setters and the fields filled by the assistant.
 */
export function useSharedForm<T extends FormValues>(
  id: SharedFormId,
  initial: T | (() => T),
  options: SharedFormOptions<T> = {},
): SharedForm<T> {
  const { registerForm } = useAssistant();
  const [values, setValues] = useState<T>(initial);
  const [assisted, setAssisted] = useState<ReadonlySet<string>>(() =>
    options.initialAssisted ? new Set(options.initialAssisted) : NOTHING_ASSISTED,
  );
  const latest = useRef({ values, options });

  useEffect(() => {
    latest.current = { values, options };
  });

  useEffect(() => {
    const currentFields = () =>
      withValues(
        latest.current.options.describe?.(latest.current.values) ?? catalogFields(id),
        latest.current.values,
      );
    return registerForm({
      id,
      describe: currentFields,
      fill: (filled, submit) => {
        const fields = currentFields();
        const kinds = Object.fromEntries(fields.map((f) => [f.name, f.kind]));
        const accepted = acceptedValues(fields, filled);
        const merged = mergeFilled(latest.current.values, accepted, kinds);
        latest.current = { ...latest.current, values: merged };
        setValues(merged);
        setAssisted(new Set(Object.keys(accepted)));
        if (submit) latest.current.options.onSubmit?.(merged);
      },
    });
  }, [id, registerForm]);

  function setValue<K extends keyof T & string>(name: K, value: T[K]) {
    setValues((current) => ({ ...current, [name]: value }));
    setAssisted((current) => {
      if (!current.has(name)) return current;
      const next = new Set(current);
      next.delete(name);
      return next;
    });
  }

  function reset(next: T) {
    setValues(next);
    setAssisted(NOTHING_ASSISTED);
  }

  return { values, setValue, assisted, reset };
}
