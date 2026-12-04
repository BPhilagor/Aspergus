import { useId } from 'react';
import { useTranslation } from 'react-i18next';
import { LANGUAGES, type Language } from '../api/types';

/** Props of `LanguageSelect`. */
export interface LanguageSelectProps {
  label: string;
  value: Language;
  onChange: (language: Language) => void;
}

/**
 * Labelled select for a content language (not the UI language).
 *
 * @param props - Label, current value and change handler.
 */
export function LanguageSelect({ label, value, onChange }: LanguageSelectProps) {
  const { t } = useTranslation();
  const id = useId();
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-sm font-medium text-slate-700">
        {label}
      </label>
      <select
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value as Language)}
        className="rounded-lg border border-slate-300 bg-white px-3 py-2"
      >
        {LANGUAGES.map((language) => (
          <option key={language} value={language}>
            {t(`language.${language}`)}
          </option>
        ))}
      </select>
    </div>
  );
}
