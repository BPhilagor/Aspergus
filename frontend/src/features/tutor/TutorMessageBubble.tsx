import type { Citation, TutorMessage } from '../../api/types';
import { ApertusBadge } from '../../components/ApertusBadge';
import { stripCitationMarkers } from './citations';
import { SourceDetails } from './SourceDetails';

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
  const isTutor = message.role === 'tutor';
  return (
    <li className={`flex flex-col gap-1 ${isTutor ? 'items-start' : 'items-end'}`}>
      <p
        className={`max-w-[90%] rounded-2xl px-4 py-2 ${isTutor ? 'bg-slate-100' : 'bg-accent text-white'}`}
      >
        {isTutor ? stripCitationMarkers(message.content) : message.content}
      </p>
      {message.citations.map((label) => (
        <SourceDetails key={label} label={label} source={sources[label]} />
      ))}
      {isTutor && message.model && <ApertusBadge model={message.model} />}
    </li>
  );
}
