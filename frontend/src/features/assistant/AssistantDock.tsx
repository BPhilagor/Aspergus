import { useCallback, useEffect, useId, useRef, useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { Button } from '../../components/Button';
import { ErrorMessage } from '../../components/ErrorMessage';
import { RichText } from '../../components/RichText';
import { SentToModelDetails } from '../../components/SentToModelDetails';
import { useStickToBottom } from '../../lib/useStickToBottom';
import { stripCitationMarkers } from '../tutor/citations';
import { AssistantMessageBubble } from './AssistantMessageBubble';
import { useAssistant } from './assistantContext';

/** The conversation, the progress line and the message box. */
function AssistantPanel({ panelId, onClose }: { panelId: string; onClose: () => void }) {
  const { t } = useTranslation();
  const inputId = useId();
  const input = useRef<HTMLInputElement>(null);
  const { messages, sources, lastSent, pending, status, draft, error, send, startNew } =
    useAssistant();
  const [message, setMessage] = useState('');
  const {
    ref: listRef,
    onScroll,
    follow,
  } = useStickToBottom<HTMLUListElement>(
    `${messages.length}:${draft}:${pending}:${status?.target}`,
  );

  useEffect(() => input.current?.focus(), []);

  useEffect(() => {
    function closeOnEscape(event: globalThis.KeyboardEvent) {
      if (event.key === 'Escape') onClose();
    }
    document.addEventListener('keydown', closeOnEscape);
    return () => document.removeEventListener('keydown', closeOnEscape);
  }, [onClose]);

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const text = message.trim();
    if (!text) return;
    setMessage('');
    follow();
    void send(text);
  }

  return (
    <section
      id={panelId}
      aria-label={t('assistant.title')}
      className="fixed right-4 bottom-20 z-40 flex max-h-[75vh] w-[min(28rem,calc(100vw-2rem))] flex-col gap-3 rounded-2xl bg-white p-4 shadow-xl ring-1 ring-slate-200"
    >
      <header className="flex items-center gap-2">
        <h2 className="text-lg font-semibold">{t('assistant.title')}</h2>
        <button
          type="button"
          onClick={() => void startNew()}
          disabled={pending}
          className="ml-auto text-xs text-slate-600 underline hover:text-accent"
        >
          {t('assistant.newConversation')}
        </button>
        <button
          type="button"
          onClick={onClose}
          aria-label={t('assistant.close')}
          className="rounded px-2 text-lg text-slate-500 hover:text-accent"
        >
          ×
        </button>
      </header>
      {messages.length === 0 && <p className="text-sm text-slate-500">{t('assistant.intro')}</p>}
      <ul
        ref={listRef}
        onScroll={onScroll}
        className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto"
        aria-live="polite"
      >
        {messages.map((item) => (
          <AssistantMessageBubble key={item.id} message={item} sources={sources} />
        ))}
        {draft ? (
          <li className="flex flex-col items-start">
            <div className="max-w-[90%] rounded-2xl bg-slate-100 px-4 py-2">
              <RichText text={stripCitationMarkers(draft)} />
            </div>
          </li>
        ) : (
          pending && (
            <li className="text-sm text-slate-500">
              {status
                ? t(`assistant.status.${status.tool}`, { target: status.target })
                : t('assistant.thinking')}
            </li>
          )
        )}
      </ul>
      {lastSent && <SentToModelDetails messages={lastSent} />}
      <ErrorMessage error={error} />
      <form onSubmit={handleSubmit} className="flex gap-2">
        <label htmlFor={inputId} className="sr-only">
          {t('assistant.messageLabel')}
        </label>
        <input
          ref={input}
          id={inputId}
          value={message}
          onChange={(event) => setMessage(event.target.value)}
          placeholder={t('assistant.placeholder')}
          className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2"
        />
        <Button type="submit" disabled={pending || message.trim() === ''}>
          {t('assistant.send')}
        </Button>
      </form>
    </section>
  );
}

/**
 * The global assistant, on every page after login (AST-01): a button in the
 * corner opens the conversation panel.
 */
export function AssistantDock() {
  const { t } = useTranslation();
  const panelId = useId();
  const launcher = useRef<HTMLButtonElement>(null);
  const { open, setOpen } = useAssistant();

  const close = useCallback(() => {
    setOpen(false);
    launcher.current?.focus();
  }, [setOpen]);

  return (
    <>
      {open && <AssistantPanel panelId={panelId} onClose={close} />}
      <button
        ref={launcher}
        type="button"
        aria-expanded={open}
        aria-controls={open ? panelId : undefined}
        onClick={() => setOpen(!open)}
        className="fixed right-4 bottom-4 z-40 rounded-full bg-accent px-5 py-3 font-semibold text-white shadow-lg hover:brightness-110 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
      >
        ✨ {open ? t('assistant.close') : t('assistant.title')}
      </button>
    </>
  );
}

/**
 * Notice shown in a shared form while some fields hold values filled by the assistant.
 *
 * @param props.count - Number of fields filled by the assistant and not edited since.
 */
export function AssistedNotice({ count }: { count: number }) {
  const { t } = useTranslation();
  if (count === 0) return null;
  return (
    <p role="status" className="rounded-lg bg-violet-50 px-3 py-2 text-sm text-violet-900">
      {t('assistant.assistedNotice')}
    </p>
  );
}
