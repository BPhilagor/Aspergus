import { useId, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { saveFeedback } from '../../api/feedback';
import type { Feedback, FeedbackKind, Rating } from '../../api/types';
import { ErrorMessage } from '../../components/ErrorMessage';

const RATINGS: readonly { rating: Rating; icon: string }[] = [
  { rating: 'up', icon: '👍' },
  { rating: 'down', icon: '👎' },
];

/** Props of `FeedbackControls`. */
export interface FeedbackControlsProps {
  kind: FeedbackKind;
  targetId: number;
  initial?: Feedback;
}

/**
 * Thumbs up/down and an optional comment or correction on one AI output (FB-01).
 * Each rating is saved at once; the comment is saved with its button.
 *
 * @param props - Rated output and its previous rating, if any.
 */
export function FeedbackControls({ kind, targetId, initial }: FeedbackControlsProps) {
  const { t } = useTranslation();
  const commentId = useId();
  const [rating, setRating] = useState<Rating | null>(initial?.rating ?? null);
  const [comment, setComment] = useState(initial?.comment ?? '');
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function save(next: Rating, text: string) {
    setError(null);
    setSaved(false);
    try {
      await saveFeedback({ kind, target_id: targetId, rating: next, comment: text });
      setRating(next);
      setSaved(true);
    } catch (caught) {
      setError(caught);
    }
  }

  return (
    <div className="flex flex-col gap-2 text-sm">
      <div className="flex items-center gap-2" role="group" aria-label={t('feedback.rate')}>
        <span className="text-slate-500">{t('feedback.rate')}</span>
        {RATINGS.map((item) => (
          <button
            key={item.rating}
            type="button"
            aria-pressed={rating === item.rating}
            aria-label={t(`feedback.${item.rating}`)}
            onClick={() => void save(item.rating, comment)}
            className={`rounded-lg px-2 py-1 ring-1 ring-slate-200 ${
              rating === item.rating ? 'bg-slate-800 text-white' : 'bg-white hover:bg-slate-50'
            }`}
          >
            {item.icon}
          </button>
        ))}
        {saved && (
          <span role="status" className="text-green-700">
            {t('feedback.saved')}
          </span>
        )}
      </div>
      {rating && (
        <div className="flex flex-col gap-1">
          <label htmlFor={commentId} className="text-slate-600">
            {t('feedback.comment')}
          </label>
          <textarea
            id={commentId}
            value={comment}
            onChange={(event) => setComment(event.target.value)}
            rows={2}
            className="rounded-lg border border-slate-300 p-2"
          />
          <button
            type="button"
            onClick={() => void save(rating, comment)}
            className="self-start text-accent underline"
          >
            {t('feedback.saveComment')}
          </button>
        </div>
      )}
      <ErrorMessage error={error} />
    </div>
  );
}
