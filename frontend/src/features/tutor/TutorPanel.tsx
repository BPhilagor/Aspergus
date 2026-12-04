import { useId, useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { Button } from '../../components/Button';
import { ErrorMessage } from '../../components/ErrorMessage';
import { SentToModelDetails } from '../../components/SentToModelDetails';
import { useStickToBottom } from '../../lib/useStickToBottom';
import { stripCitationMarkers } from './citations';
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
  const { messages, sources, lastSent, pending, draft, error, ask } = useTutor(attemptId);
  const [question, setQuestion] = useState('');
  const {
    ref: listRef,
    onScroll,
    follow,
  } = useStickToBottom<HTMLUListElement>(`${messages.length}:${draft}:${pending}`);

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const text = question.trim();
    if (!text) return;
    setQuestion('');
    follow();
    void ask(text);
  }

  return (
    <aside className="flex flex-col gap-3 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
      <h2 className="text-lg font-semibold">{t('tutor.title')}</h2>
      <p className="text-sm text-slate-500">{t('tutor.intro')}</p>
      {lastSent && <SentToModelDetails messages={lastSent} />}
      <ul
        ref={listRef}
        onScroll={onScroll}
        className="flex max-h-96 flex-col gap-3 overflow-y-auto"
        aria-live="polite"
      >
        {messages.map((message) => (
          <TutorMessageBubble key={message.id} message={message} sources={sources} />
        ))}
        {draft ? (
          <li className="flex flex-col items-start">
            <p className="max-w-[90%] rounded-2xl bg-slate-100 px-4 py-2">
              {stripCitationMarkers(draft)}
            </p>
          </li>
        ) : (
          pending && <li className="text-sm text-slate-500">{t('tutor.thinking')}</li>
        )}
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
    </aside>
  );
}
