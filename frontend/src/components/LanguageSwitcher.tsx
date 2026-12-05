import { useId, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { LANGUAGES, type Language } from '../api/types';
import { useAuth } from '../features/auth/authContext';

/**
 * Select box changing the user's language: the UI at once, and the account, so the
 * choice survives a reload and the model replies and courses follow it.
 */
export function LanguageSwitcher() {
  const { t, i18n } = useTranslation();
  const { setLanguage } = useAuth();
  const [failed, setFailed] = useState(false);
  const id = useId();
  const change = (language: Language) => {
    setFailed(false);
    setLanguage(language).catch(() => setFailed(true));
  };
  return (
    <div className="flex items-center gap-2 text-sm">
      <label htmlFor={id} className="sr-only">
        {t('language.label')}
      </label>
      <select
        id={id}
        value={i18n.resolvedLanguage}
        onChange={(event) => change(event.target.value as Language)}
        className="rounded-md border border-slate-300 bg-white px-2 py-1"
      >
        {LANGUAGES.map((language) => (
          <option key={language} value={language}>
            {t(`language.${language}`)}
          </option>
        ))}
      </select>
      {failed && (
        <span role="alert" className="text-red-700">
          {t('language.saveFailed')}
        </span>
      )}
    </div>
  );
}
