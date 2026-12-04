import { useCallback } from 'react';
import { useTranslation } from 'react-i18next';
import { previewExercise } from '../../api/sessions';
import { ErrorMessage } from '../../components/ErrorMessage';
import { useAsync } from '../../lib/useAsync';

/**
 * Sample instance of an exercise with its solution, for the teacher (SES-05).
 *
 * @param props.exerciseId - Exercise to preview.
 */
export function ExercisePreviewPanel({ exerciseId }: { exerciseId: number }) {
  const { t } = useTranslation();
  const load = useCallback(() => previewExercise(exerciseId), [exerciseId]);
  const { data, error, reload } = useAsync(load);
  if (error) return <ErrorMessage error={error} />;
  if (!data) return <p className="text-sm text-slate-500">{t('common.loading')}</p>;
  return (
    <div className="flex flex-col gap-2 rounded-lg bg-slate-50 p-3 text-sm">
      <p className="font-medium">{data.exercise.prompt}</p>
      {data.exercise.options.length > 0 && (
        <ul className="list-disc pl-5">
          {data.exercise.options.map((option) => (
            <li key={option.id}>{option.text}</li>
          ))}
        </ul>
      )}
      <p>
        <span className="font-medium">{t('editor.expected')}</span> {data.expected}
      </p>
      {data.hints.map((hint, index) => (
        <p key={index} className="text-slate-600">
          💡 {hint}
        </p>
      ))}
      <p className="text-slate-600">{data.explanation}</p>
      <button
        type="button"
        onClick={() => void reload()}
        className="self-start text-accent underline"
      >
        {t('editor.redraw')}
      </button>
    </div>
  );
}
