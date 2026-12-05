import { useId } from 'react';
import { useTranslation } from 'react-i18next';
import { LANGUAGES, type Language } from '../api/types';
import { assistedClasses } from '../features/assistant/assisted';

/** Props of `LanguageSelect`. */
export interface LanguageSelectProps {
  label: string;
  value: Language;
  onChange: (language: Language) => void;
  /** The assistant chose the value and the user did not change it since (AST-04). */
  assisted?: boolean;
}

/**
 * Labelled select for a content language (not the UI language).
 *
 * @param props - Label, current value, change handler and assisted flag.
 */
export function LanguageSelect({ label, value, onChange, assisted = false }: LanguageSelectProps) {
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
        className={`rounded-lg border border-slate-300 px-3 py-2 ${assisted ? assistedClasses(true) : 'bg-white'}`}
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
