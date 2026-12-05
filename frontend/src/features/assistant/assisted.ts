/** Classes added to a field whose value was filled by the assistant (AST-04). */
export const ASSISTED_FIELD_CLASSES = 'bg-violet-50 ring-2 ring-violet-300';

/**
 * Returns the extra classes of a field, depending on who filled it.
 *
 * @param assisted - Whether the assistant filled the field and the user did not edit it since.
 * @returns The classes to add, or an empty string.
 */
export function assistedClasses(assisted: boolean): string {
  return assisted ? ASSISTED_FIELD_CLASSES : '';
}
