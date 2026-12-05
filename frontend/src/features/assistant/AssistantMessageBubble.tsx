import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import type { AssistantAction, AssistantMessage, Citation } from '../../api/types';
import { ApertusBadge } from '../../components/ApertusBadge';
import { RichText } from '../../components/RichText';
import { stripCitationMarkers } from '../tutor/citations';
import { SourceDetails } from '../tutor/SourceDetails';

/** One action the assistant ran, as a short line under its reply. */
function ActionNote({ action }: { action: AssistantAction }) {
  const { t } = useTranslation();
  if (action.type === 'navigate') {
    return (
      <li>
        🧭{' '}
        <Link to={action.path} className="underline hover:text-accent">
          {t('assistant.action.navigate', { path: action.path })}
        </Link>
      </li>
    );
  }
  return (
    <li>
      ✏️{' '}
      {t(action.submit ? 'assistant.action.submit_form' : 'assistant.action.fill_form', {
        form: t(`assistant.forms.${action.form}`, { defaultValue: action.form }),
      })}
    </li>
  );
}

/**
 * One chat bubble; assistant replies list the actions they ran and their cited
 * course excerpts (AST-01, TUT-03, DOC-05).
 *
 * @param props.message - Message to render.
 * @param props.sources - Known sources by citation label.
 */
export function AssistantMessageBubble({
  message,
  sources,
}: {
  message: AssistantMessage;
  sources: Record<string, Citation>;
}) {
  const fromAssistant = message.role === 'assistant';
  return (
    <li className={`flex flex-col gap-1 ${fromAssistant ? 'items-start' : 'items-end'}`}>
      {fromAssistant ? (
        <div className="max-w-[90%] rounded-2xl bg-slate-100 px-4 py-2">
          <RichText text={stripCitationMarkers(message.content)} />
        </div>
      ) : (
        <p className="max-w-[90%] rounded-2xl bg-accent px-4 py-2 whitespace-pre-line text-white">
          {message.content}
        </p>
      )}
      {message.actions.length > 0 && (
        <ul className="flex flex-col gap-0.5 text-xs text-slate-600">
          {message.actions.map((action, index) => (
            <ActionNote key={index} action={action} />
          ))}
        </ul>
      )}
      {message.citations.map((label) => (
        <SourceDetails key={label} label={label} source={sources[label]} />
      ))}
      {fromAssistant && message.model && <ApertusBadge model={message.model} />}
    </li>
  );
}
