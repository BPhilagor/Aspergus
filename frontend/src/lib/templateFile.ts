/** Key under which a `.json` import may wrap its list of templates. */
export const TEMPLATES_KEY = 'templates';

/** Error raised when an import file is not JSON or has no templates. */
export class TemplateFileError extends Error {
  readonly reason: 'invalid_json' | 'no_templates';

  /** @param reason - `invalid_json` or `no_templates`, used as an i18n key suffix. */
  constructor(reason: 'invalid_json' | 'no_templates') {
    super(reason);
    this.name = 'TemplateFileError';
    this.reason = reason;
  }
}

/**
 * Extracts raw templates from the text of an import file (SES-03).
 *
 * Accepts a single template object, an array of templates, or an object
 * `{ "templates": [...] }`. Templates themselves are validated by the backend.
 *
 * @param text - File content.
 * @returns The raw templates.
 * @throws {TemplateFileError} When the text is not JSON or holds no template.
 */
export function parseTemplateFile(text: string): unknown[] {
  let data: unknown;
  try {
    data = JSON.parse(text);
  } catch {
    throw new TemplateFileError('invalid_json');
  }
  const wrapped =
    typeof data === 'object' && data !== null && !Array.isArray(data) && TEMPLATES_KEY in data
      ? (data as Record<string, unknown>)[TEMPLATES_KEY]
      : data;
  const templates = Array.isArray(wrapped) ? wrapped : [wrapped];
  if (templates.length === 0 || templates.some((t) => typeof t !== 'object' || t === null)) {
    throw new TemplateFileError('no_templates');
  }
  return templates;
}
