import { useTranslation } from 'react-i18next';
import type { SentMessage } from '../api/types';

/**
 * Collapsible view of exactly what was sent to the model, after
 * pseudonymization (PRIV-03).
 *
 * @param props.messages - Sanitized messages returned by the backend.
 */
export function SentToModelDetails({ messages }: { messages: SentMessage[] }) {
  const { t } = useTranslation();
  return (
    <details className="text-xs text-slate-600">
      <summary className="cursor-pointer">🔒 {t('tutor.sentToModel')}</summary>
      <p className="my-1">{t('tutor.sentExplanation')}</p>
      <pre className="max-h-64 overflow-auto rounded bg-slate-50 p-2 whitespace-pre-wrap">
        {messages.map((m) => `[${m.role}]\n${m.content}`).join('\n\n')}
      </pre>
    </details>
  );
}
