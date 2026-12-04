import { useId, useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { Button } from '../../components/Button';
import { ErrorMessage } from '../../components/ErrorMessage';
import { TutorMessageBubble } from './TutorMessageBubble';
import { useTutor } from './useTutor';

/**
 * Chat with the Socratic tutor about the current exercise (TUT-01, UI-07),
 * with a view of exactly what was sent to the model (PRIV-03).
 *
 * @param props.attemptId - Current attempt; mount with `key={attemptId}`.
 */
export function TutorPanel({ attemptId }: { attemptId: number }) {
  const { t } = useTranslation();
  const inputId = useId();
  const { messages, sources, lastSent, pending, error, ask } = useTutor(attemptId);
  const [question, setQuestion] = useState('');

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const text = question.trim();
    if (!text) return;
    setQuestion('');
    void ask(text);
  }

  return (
    <aside className="flex flex-col gap-3 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
      <h2 className="text-lg font-semibold">{t('tutor.title')}</h2>
      <p className="text-sm text-slate-500">{t('tutor.intro')}</p>
      <ul className="flex max-h-96 flex-col gap-3 overflow-y-auto" aria-live="polite">
        {messages.map((message) => (
          <TutorMessageBubble key={message.id} message={message} sources={sources} />
        ))}
        {pending && <li className="text-sm text-slate-500">{t('tutor.thinking')}</li>}
      </ul>
      <ErrorMessage error={error} />
      <form onSubmit={handleSubmit} className="flex gap-2">
        <label htmlFor={inputId} className="sr-only">
          {t('tutor.questionLabel')}
        </label>
        <input
          id={inputId}
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder={t('tutor.placeholder')}
          className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2"
        />
        <Button type="submit" disabled={pending || question.trim() === ''}>
          {t('tutor.send')}
        </Button>
      </form>
      {lastSent && (
        <details className="text-xs text-slate-600">
          <summary className="cursor-pointer">🔒 {t('tutor.sentToModel')}</summary>
          <p className="my-1">{t('tutor.sentExplanation')}</p>
          <pre className="max-h-64 overflow-auto rounded bg-slate-50 p-2 whitespace-pre-wrap">
            {lastSent.map((m) => `[${m.role}]\n${m.content}`).join('\n\n')}
          </pre>
        </details>
      )}
    </aside>
  );
}
