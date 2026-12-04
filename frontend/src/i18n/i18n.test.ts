import { describe, expect, it } from 'vitest';
import { TRANSLATED_ERROR_CODES } from '../lib/errors';
import { DEFAULT_LANGUAGE, RESOURCES, resolveLanguage } from './index';

function flattenKeys(value: object, prefix = ''): string[] {
  return Object.entries(value).flatMap(([key, child]) =>
    typeof child === 'object' && child !== null
      ? flattenKeys(child as object, `${prefix}${key}.`)
      : [`${prefix}${key}`],
  );
}

describe('translations', () => {
  const reference = flattenKeys(RESOURCES[DEFAULT_LANGUAGE].translation).sort();

  it.each(Object.keys(RESOURCES))(
    '%s has exactly the same keys as the default language',
    (lang) => {
      const resource = RESOURCES[lang as keyof typeof RESOURCES].translation;
      expect(flattenKeys(resource).sort()).toEqual(reference);
    },
  );

  it('translates every known backend error code', () => {
    for (const code of TRANSLATED_ERROR_CODES) expect(reference).toContain(`errors.${code}`);
  });
});

describe('resolveLanguage', () => {
  it('matches the base language of a browser tag', () => {
    expect(resolveLanguage('de-CH')).toBe('de');
    expect(resolveLanguage('IT')).toBe('it');
  });

  it('falls back to the default language', () => {
    expect(resolveLanguage('ja-JP')).toBe(DEFAULT_LANGUAGE);
    expect(resolveLanguage(undefined)).toBe(DEFAULT_LANGUAGE);
  });
});
