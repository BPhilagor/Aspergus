import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';
import { LANGUAGES, type Language } from '../api/types';
import de from './locales/de.json';
import en from './locales/en.json';
import fr from './locales/fr.json';
import it from './locales/it.json';

/** Language used when the browser language is not supported. */
export const DEFAULT_LANGUAGE: Language = 'fr';

/** Translation resources, one entry per supported language. */
export const RESOURCES = {
  fr: { translation: fr },
  de: { translation: de },
  it: { translation: it },
  en: { translation: en },
} as const;

/**
 * Picks the supported language matching a BCP 47 tag such as `de-CH`.
 *
 * @param tag - Browser language tag.
 * @returns The matching supported language, or `DEFAULT_LANGUAGE`.
 */
export function resolveLanguage(tag: string | undefined): Language {
  const base = tag?.split('-')[0]?.toLowerCase();
  return LANGUAGES.find((language) => language === base) ?? DEFAULT_LANGUAGE;
}

void i18n.use(initReactI18next).init({
  resources: RESOURCES,
  lng: resolveLanguage(typeof navigator === 'undefined' ? undefined : navigator.language),
  fallbackLng: DEFAULT_LANGUAGE,
  interpolation: { escapeValue: false },
});

export default i18n;
