import { useTranslation } from 'react-i18next';

/** One session the statistics can be scoped to. */
export interface ScopeOption {
  id: number;
  label: string;
}

interface SessionSelectProps {
  options: ScopeOption[];
  value: number | null;
  onChange: (sessionId: number | null) => void;
}

/**
 * Chooses the session the statistics are computed on (STAT-01, STAT-04).
 * `null` keeps the automatic scope: the session answered most recently.
 *
 * @param props.options - Sessions the viewer can choose, oldest first.
 * @param props.value - Selected session, or `null` for the automatic scope.
 * @param props.onChange - Called with the selected session.
 */
export function SessionSelect({ options, value, onChange }: SessionSelectProps) {
  const { t } = useTranslation();
  if (options.length === 0) return null;
  return (
    <label className="flex min-w-0 flex-wrap items-center gap-2 text-sm">
      <span className="shrink-0 text-slate-600">{t('stats.scopeLabel')}</span>
      <select
        className="w-full min-w-0 max-w-full truncate rounded-lg border border-slate-300 bg-white px-2 py-1"
        value={value === null ? '' : String(value)}
        onChange={(event) =>
          onChange(event.target.value === '' ? null : Number(event.target.value))
        }
      >
        <option value="">{t('stats.scopeLatest')}</option>
        {options.map((option) => (
          <option key={option.id} value={String(option.id)}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}
