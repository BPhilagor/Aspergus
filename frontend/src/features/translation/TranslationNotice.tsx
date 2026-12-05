import { useTranslation } from 'react-i18next';
import type { TranslationStatus } from '../../api/types';
import { LlmActivity } from '../../components/LlmActivity';

/**
 * Tells the student that Apertus is translating the course now, and why they wait:
 * it happens once, the translation is then stored (D-66).
 *
 * @param props.status - Status with the source and target languages.
 */
export function TranslationInProgress({ status }: { status: TranslationStatus }) {
  const { t } = useTranslation();
  return (
    <LlmActivity
      label={t('translation.inProgress', {
        from: t(`language.${status.source_language}`),
        to: t(`language.${status.target_language}`),
      })}
      hint={t('translation.why')}
    />
  );
}

/**
 * Small note on a course shown translated: from which language, and whether some
 * texts stayed in the original.
 *
 * @param props.status - Translation status; nothing is shown when no translation applies.
 */
export function TranslatedNote({ status }: { status: TranslationStatus }) {
  const { t } = useTranslation();
  if (!status.needed) return null;
  return (
    <p className="text-xs text-slate-500">
      {t('translation.done', { from: t(`language.${status.source_language}`) })}
      {status.failed > 0 || status.missing > 0 ? ` ${t('translation.partial')}` : ''}
    </p>
  );
}
