import type { FieldKind, FieldValue, FormFieldSpec } from '../../api/types';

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
 * Maps requested items to the options they name: the exact option (ignoring case),
 * else every option containing the item, so "fraction" selects the fraction skills.
 *
 * @param requested - Items filled by the assistant.
 * @param options - Options of the field.
 * @returns The named options, in option order, without duplicates.
 */
export function matchOptions(requested: string[], options: string[]): string[] {
  const named = new Set<string>();
  for (const item of requested) {
    const term = item.trim().toLowerCase();
    const exact = options.find((option) => option.toLowerCase() === term);
    if (exact !== undefined) named.add(exact);
    else if (term)
      options.filter((o) => o.toLowerCase().includes(term)).forEach((o) => named.add(o));
  }
  return options.filter((option) => named.has(option));
}

/**
 * Keeps the filled values that belong to known fields and fit their kind; list
 * values of fields with options are mapped to the options they name.
 *
 * @param fields - Current fields of the form.
 * @param values - Values filled by the assistant.
 * @returns The values to apply.
 */
export function acceptedValues(fields: FormFieldSpec[], values: FormValues): FormValues {
  const accepted: FormValues = {};
  for (const field of fields) {
    const value = values[field.name];
    if (value === undefined || !fitsKind(field.kind, value)) continue;
    const options = field.options ?? [];
    accepted[field.name] =
      field.kind === 'multiselect' && Array.isArray(value) && options.length > 0
        ? matchOptions(value, options)
        : value;
  }
  return accepted;
}
