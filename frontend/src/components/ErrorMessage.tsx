import { useTranslation } from 'react-i18next';
import { ApiError } from '../api/client';
import { errorMessageKey } from '../lib/errors';

/** Separator between the parts of a field location, e.g. `templates › 1 › skill`. */
const LOCATION_SEPARATOR = ' › ';

/**
 * Shows a translated, user-facing message for a caught error, followed by
 * the backend's field-level details when there are any (e.g. invalid templates).
 *
 * @param props.error - The caught value, or `null` to render nothing.
 */
export function ErrorMessage({ error }: { error: unknown }) {
  const { t } = useTranslation();
  if (error === null || error === undefined) return null;
  const details = error instanceof ApiError ? error.details : [];
  return (
    <div role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
      <p>{t(errorMessageKey(error))}</p>
      {details.length > 0 && (
        <ul className="mt-2 list-disc space-y-1 pl-5 font-mono text-xs">
          {details.map((detail, index) => (
            <li key={index}>
              {detail.loc.join(LOCATION_SEPARATOR)}: {detail.message}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
