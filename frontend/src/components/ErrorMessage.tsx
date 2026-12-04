import { useTranslation } from 'react-i18next';
import { errorMessageKey } from '../lib/errors';

/**
 * Shows a translated, user-facing message for a caught error.
 *
 * @param props.error - The caught value, or `null` to render nothing.
 */
export function ErrorMessage({ error }: { error: unknown }) {
  const { t } = useTranslation();
  if (error === null || error === undefined) return null;
  return (
    <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
      {t(errorMessageKey(error))}
    </p>
  );
}
