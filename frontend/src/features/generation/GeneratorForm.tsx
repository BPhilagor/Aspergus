import { useId, useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { generateExercises } from '../../api/generation';
import type { ExerciseType, GenerationProgress, GenerationResult, Language } from '../../api/types';
import { Button } from '../../components/Button';
import { ErrorMessage } from '../../components/ErrorMessage';
import { FormField } from '../../components/FormField';
import { LanguageSelect } from '../../components/LanguageSelect';
import { LlmActivity } from '../../components/LlmActivity';
import {
  DEFAULT_GENERATED_DIFFICULTY,
  DEFAULT_GENERATED_EXERCISES,
  MAX_DIFFICULTY,
  MAX_GENERATED_EXERCISES,
  MIN_DIFFICULTY,
} from './constants';
import { GenerationReport } from './GenerationReport';
import { parseSkills } from './skills';

const EXERCISE_TYPES: readonly ExerciseType[] = ['numeric', 'mcq'];
const DIFFICULTIES = Array.from(
  { length: MAX_DIFFICULTY - MIN_DIFFICULTY + 1 },
  (_, offset) => MIN_DIFFICULTY + offset,
);

/** Props of `GeneratorForm`. */
export interface GeneratorFormProps {
  sessionId: number;
  language: Language;
  onGenerated: () => Promise<void>;
}

/**
 * Asks Apertus to write exercises from the teacher's objectives and course
 * documents (GEN-01, GEN-05), then reports what the verifier kept (GEN-02).
 *
 * @param props - Session, its language (default for the exercises) and a reload callback.
 */
export function GeneratorForm({ sessionId, language, onGenerated }: GeneratorFormProps) {
  const { t } = useTranslation();
  const objectivesId = useId();
  const difficultyId = useId();
  const [objectives, setObjectives] = useState('');
  const [skills, setSkills] = useState('');
  const [count, setCount] = useState(DEFAULT_GENERATED_EXERCISES);
  const [difficulty, setDifficulty] = useState(DEFAULT_GENERATED_DIFFICULTY);
  const [types, setTypes] = useState<ExerciseType[]>([...EXERCISE_TYPES]);
  const [targetLanguage, setTargetLanguage] = useState(language);
  const [useDocuments, setUseDocuments] = useState(true);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [result, setResult] = useState<GenerationResult | null>(null);
  const [progress, setProgress] = useState<GenerationProgress | null>(null);

  function toggleType(type: ExerciseType) {
    setTypes((current) =>
      current.includes(type) ? current.filter((item) => item !== type) : [...current, type],
    );
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setPending(true);
    setError(null);
    setResult(null);
    setProgress(null);
    try {
      const generated = await generateExercises(
        sessionId,
        {
          objectives: objectives.trim(),
          skills: parseSkills(skills),
          count,
          difficulty,
          types,
          language: targetLanguage,
          use_documents: useDocuments,
        },
        setProgress,
      );
      setResult(generated);
      await onGenerated();
    } catch (caught) {
      setError(caught);
    } finally {
      setPending(false);
    }
  }

  const canSubmit = !pending && objectives.trim() !== '' && types.length > 0;
  return (
    <section className="flex flex-col gap-3 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
      <h2 className="text-lg font-semibold">✨ {t('generator.title')}</h2>
      <p className="text-sm text-slate-500">{t('generator.intro')}</p>
      <form onSubmit={(event) => void handleSubmit(event)} className="flex flex-col gap-3">
        <label htmlFor={objectivesId} className="text-sm font-medium text-slate-700">
          {t('generator.objectives')}
        </label>
        <textarea
          id={objectivesId}
          value={objectives}
          onChange={(event) => setObjectives(event.target.value)}
          placeholder={t('generator.objectivesPlaceholder')}
          rows={3}
          required
          className="rounded-lg border border-slate-300 p-3"
        />
        <FormField
          label={t('generator.skills')}
          hint={t('generator.skillsHint')}
          value={skills}
          onChange={(event) => setSkills(event.target.value)}
        />
        <div className="grid grid-cols-2 gap-3">
          <FormField
            label={t('generator.count')}
            type="number"
            min={1}
            max={MAX_GENERATED_EXERCISES}
            value={count}
            onChange={(event) => setCount(Number(event.target.value))}
          />
          <div className="flex flex-col gap-1">
            <label htmlFor={difficultyId} className="text-sm font-medium text-slate-700">
              {t('generator.difficulty')}
            </label>
            <select
              id={difficultyId}
              value={difficulty}
              onChange={(event) => setDifficulty(Number(event.target.value))}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2"
            >
              {DIFFICULTIES.map((level) => (
                <option key={level} value={level}>
                  {t('editor.difficulty', { level })}
                </option>
              ))}
            </select>
          </div>
        </div>
        <LanguageSelect
          label={t('generator.language')}
          value={targetLanguage}
          onChange={setTargetLanguage}
        />
        <fieldset className="flex flex-wrap gap-4 text-sm">
          <legend className="mb-1 font-medium text-slate-700">{t('generator.types')}</legend>
          {EXERCISE_TYPES.map((type) => (
            <label key={type} className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={types.includes(type)}
                onChange={() => toggleType(type)}
              />
              {t(`editor.type.${type}`)}
            </label>
          ))}
        </fieldset>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={useDocuments}
            onChange={(event) => setUseDocuments(event.target.checked)}
          />
          {t('generator.useDocuments')}
        </label>
        <Button type="submit" disabled={!canSubmit}>
          {t(pending ? 'generator.pending' : 'generator.submit')}
        </Button>
      </form>
      {pending && (
        <LlmActivity
          label={t(`generator.stage.${progress?.stage ?? 'writing'}`)}
          tokens={progress?.tokens ?? 0}
          hint={t('generator.pendingHint')}
        />
      )}
      <ErrorMessage error={error} />
      {result && <GenerationReport result={result} />}
    </section>
  );
}
