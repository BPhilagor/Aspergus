import { useId, useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import type { PublicExercise } from '../../api/types';
import { Button } from '../../components/Button';
import { MAX_ANSWER_LENGTH } from '../../lib/constants';
import { ExerciseWidget } from '../../widgets/ExerciseWidget';

/** Props of `AnswerForm`. */
export interface AnswerFormProps {
  exercise: PublicExercise;
  disabled: boolean;
  onSubmit: (answer: string) => void;
}

/**
 * Answer input: a number field for numeric exercises, a text field for short-text
 * ones, radio choices for MCQs,
 * and the exercise's widget, which follows or sets the answer (SOLVE-06).
 *
 * @param props - Exercise, disabled flag and submit handler.
 */
export function AnswerForm({ exercise, disabled, onSubmit }: AnswerFormProps) {
  const { t } = useTranslation();
  const inputId = useId();
  const [value, setValue] = useState('');
  const isNumeric = exercise.type === 'numeric';

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (value.trim() !== '') onSubmit(value.trim());
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-4">
      {exercise.widget && (
        <ExerciseWidget
          widget={exercise.widget}
          values={exercise.values}
          language={exercise.language}
          answer={isNumeric ? value : ''}
          onAnswer={isNumeric && !disabled ? setValue : undefined}
        />
      )}
      {exercise.type === 'mcq' ? (
        <fieldset className="flex flex-col gap-2" disabled={disabled}>
          <legend className="sr-only">{t('player.chooseOption')}</legend>
          {exercise.options.map((option) => (
            <label
              key={option.id}
              className="flex cursor-pointer items-center gap-3 rounded-xl border border-slate-300 px-4 py-3 transition-colors has-[:checked]:border-accent has-[:checked]:bg-accent/5"
            >
              <input
                type="radio"
                name="answer"
                value={option.id}
                checked={value === option.id}
                onChange={() => setValue(option.id)}
              />
              {option.text}
            </label>
          ))}
        </fieldset>
      ) : (
        <div className="flex flex-col gap-1">
          <label htmlFor={inputId} className="text-sm font-medium text-slate-700">
            {t('player.yourAnswer')}
          </label>
          <div className="flex items-center gap-2">
            <input
              id={inputId}
              inputMode={isNumeric ? 'decimal' : 'text'}
              autoComplete="off"
              maxLength={MAX_ANSWER_LENGTH}
              disabled={disabled}
              value={value}
              onChange={(event) => setValue(event.target.value)}
              className={`${isNumeric ? 'w-48' : 'w-full max-w-md'} rounded-lg border border-slate-300 px-3 py-2 text-lg`}
            />
            {exercise.unit && <span className="text-slate-600">{exercise.unit}</span>}
          </div>
          {isNumeric && <p className="text-xs text-slate-500">{t('player.numericHint')}</p>}
        </div>
      )}
      <Button type="submit" disabled={disabled || value.trim() === ''} className="self-start">
        {t('player.check')}
      </Button>
    </form>
  );
}
