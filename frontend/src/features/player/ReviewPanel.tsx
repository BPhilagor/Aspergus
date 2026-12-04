import { useTranslation } from 'react-i18next';
import { Button } from '../../components/Button';
import type { ExerciseStatus } from '../../api/types';

interface ReviewPanelProps {
  item: ExerciseStatus;
  onClose: () => void;
}

/**
 * Read-only reminder of an answered exercise: its prompt, the answer given, the
 * expected answer and the explanation (SOLVE-03, SOLVE-05).
 *
 * @param props.item - Status of the answered exercise.
 * @param props.onClose - Called when the student goes back to the current exercise.
 */
export function ReviewPanel({ item, onClose }: ReviewPanelProps) {
  const { t } = useTranslation();
  return (
    <section className="flex flex-col gap-4 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
      <p className="text-sm text-slate-500">
        {t('player.reviewTitle', { number: item.position + 1 })}
      </p>
      <h1 className="text-xl font-semibold">{item.prompt}</h1>
      <p className={item.correct ? 'text-green-700' : 'text-red-700'}>
        {item.correct ? t('player.correct') : t('player.incorrect')}
      </p>
      <dl className="flex flex-col gap-2 text-sm">
        <div>
          <dt className="text-slate-500">{t('player.yourAnswer')}</dt>
          <dd className="font-medium">{item.answer}</dd>
        </div>
        <div>
          <dt className="text-slate-500">{t('player.expectedLabel')}</dt>
          <dd className="font-medium">{item.expected}</dd>
        </div>
      </dl>
      <p className="text-slate-600">{item.explanation}</p>
      {item.hints_used > 0 && (
        <p className="text-sm text-slate-500">
          {t('player.hintsUsed', { count: item.hints_used })}
        </p>
      )}
      <Button type="button" onClick={onClose}>
        {t('player.reviewBack')}
      </Button>
    </section>
  );
}
