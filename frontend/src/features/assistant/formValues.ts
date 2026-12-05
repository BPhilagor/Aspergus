import type { FieldKind, FieldValue } from '../../api/types';

/** Values of a shared form, by field name. */
export type FormValues = Record<string, FieldValue>;

/**
 * Tells whether a value has the shape its field kind expects. The server already
 * checked it; this guards the form state against any mismatch.
 *
 * @param kind - Field kind.
 * @param value - Value to put in the field.
 * @returns `true` when the form can hold the value.
 */
export function fitsKind(kind: FieldKind, value: FieldValue): boolean {
  switch (kind) {
    case 'text':
    case 'textarea':
    case 'select':
      return typeof value === 'string';
    case 'number':
      return typeof value === 'number' && Number.isFinite(value);
    case 'boolean':
      return typeof value === 'boolean';
    case 'multiselect':
      return Array.isArray(value) && value.every((item) => typeof item === 'string');
    case 'number_map':
      return (
        typeof value === 'object' &&
        !Array.isArray(value) &&
        Object.values(value).every((item) => typeof item === 'number')
      );
  }
}

/**
 * Keeps the filled values that belong to known fields and fit their kind.
 *
 * @param kinds - Kind of each field of the form, by name.
 * @param values - Values filled by the assistant.
 * @returns The values to apply.
 */
export function acceptedValues(
  kinds: Readonly<Record<string, FieldKind>>,
  values: FormValues,
): FormValues {
  return Object.fromEntries(
    Object.entries(values).filter(([name, value]) => {
      const kind = kinds[name];
      return kind !== undefined && fitsKind(kind, value);
    }),
  );
}
