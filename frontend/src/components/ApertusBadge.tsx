import { useTranslation } from 'react-i18next';

/**
 * Shows which model produced an AI output and where data is processed (APX-01).
 *
 * @param props.model - Model ID returned by the backend.
 */
export function ApertusBadge({ model }: { model: string }) {
  const { t } = useTranslation();
  return (
    <p className="text-xs text-slate-500">
      🇨🇭 {t('apertus.badge')} · <span className="font-mono">{model}</span>
    </p>
  );
}
