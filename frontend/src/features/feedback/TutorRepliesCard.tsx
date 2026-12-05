import { useCallback } from 'react';
import { useTranslation } from 'react-i18next';
import {
  feedbackExportUrl,
  feedbackKey,
  fetchFeedback,
  fetchTutorReplies,
  indexFeedback,
} from '../../api/feedback';
import { ErrorMessage } from '../../components/ErrorMessage';
import { useAsync } from '../../lib/useAsync';
import { RichText } from '../../components/RichText';
import { stripCitationMarkers } from '../tutor/citations';
import { FeedbackControls } from './FeedbackControls';

/**
 * Latest tutor replies of the class with rating controls, and the open
 * dataset export (FB-01, FB-03, UI-05).
 *
 * @param props.classId - Class identifier.
 */
export function TutorRepliesCard({ classId }: { classId: number }) {
  const { t } = useTranslation();
  const loadReplies = useCallback(() => fetchTutorReplies(classId), [classId]);
  const loadFeedback = useCallback(() => fetchFeedback(classId), [classId]);
  const replies = useAsync(loadReplies);
  const feedback = useAsync(loadFeedback);
  const ratings = indexFeedback(feedback.data ?? []);

  return (
    <section className="flex flex-col gap-3 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold">{t('feedback.tutorTitle')}</h2>
        <a href={feedbackExportUrl(classId)} download className="text-sm text-accent underline">
          ⬇ {t('feedback.export')}
        </a>
      </div>
      <p className="text-sm text-slate-500">{t('feedback.tutorIntro')}</p>
      <ErrorMessage error={replies.error ?? feedback.error} />
      {replies.data?.length === 0 && <p className="text-slate-500">{t('feedback.noReply')}</p>}
      {feedback.data && (
        <ul className="flex flex-col gap-4">
          {replies.data?.map((reply) => (
            <li key={reply.message_id} className="flex flex-col gap-2 border-t pt-3">
              <p className="text-xs text-slate-500">
                {reply.student_name} · {reply.exercise_prompt}
              </p>
              <p>
                <span className="font-medium">{t('feedback.question')}</span> {reply.question}
              </p>
              <div className="rounded-xl bg-slate-100 px-3 py-2">
                <RichText text={stripCitationMarkers(reply.reply)} />
              </div>
              <FeedbackControls
                kind="tutor_reply"
                targetId={reply.message_id}
                initial={ratings.get(feedbackKey('tutor_reply', reply.message_id))}
              />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
