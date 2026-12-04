import { useTranslation } from 'react-i18next';
import { documentFileUrl } from '../../api/documents';
import type { Citation, TutorMessage } from '../../api/types';
import { ApertusBadge } from '../../components/ApertusBadge';
import { parseCitation, stripCitationMarkers } from './citations';

/**
 * One chat bubble; tutor replies list their cited course excerpts (TUT-03, DOC-05).
 *
 * @param props.message - Message to render.
 * @param props.sources - Known sources by citation label.
 */
export function TutorMessageBubble({
  message,
  sources,
}: {
  message: TutorMessage;
  sources: Record<string, Citation>;
}) {
  const { t } = useTranslation();
  const isTutor = message.role === 'tutor';
  return (
    <li className={`flex flex-col gap-1 ${isTutor ? 'items-start' : 'items-end'}`}>
      <p
        className={`max-w-[90%] rounded-2xl px-4 py-2 ${isTutor ? 'bg-slate-100' : 'bg-accent text-white'}`}
      >
        {isTutor ? stripCitationMarkers(message.content) : message.content}
      </p>
      {message.citations.map((label) => {
        const ref = parseCitation(label);
        const source = sources[label];
        if (!ref) return null;
        return (
          <details key={label} className="max-w-[90%] text-xs text-slate-600">
            <summary className="cursor-pointer">
              📖{' '}
              {t('tutor.source', { title: source?.document_title ?? label, index: ref.index + 1 })}
            </summary>
            {source && <blockquote className="mt-1 border-l-2 pl-2">{source.text}</blockquote>}
            <a
              href={documentFileUrl(ref.documentId)}
              target="_blank"
              rel="noopener noreferrer"
              className="text-accent underline"
            >
              {t('tutor.openDocument')}
            </a>
          </details>
        );
      })}
      {isTutor && message.model && <ApertusBadge model={message.model} />}
    </li>
  );
}
