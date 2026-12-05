import { useEffect, useId, useState, type FormEvent } from 'react';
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
  SKILL_LIST_SEPARATOR,
} from './constants';
import { AssistedNotice } from '../assistant/AssistantDock';
import { assistedClasses } from '../assistant/assisted';
import { SHARED_FORM_IDS } from '../assistant/formCatalog';
import { useSharedForm } from '../assistant/useSharedForm';
import { GenerationReport } from './GenerationReport';
import { parseSkills } from './skills';

const EXERCISE_TYPES: readonly ExerciseType[] = ['numeric', 'mcq'];
const DIFFICULTIES = Array.from(
  { length: MAX_DIFFICULTY - MIN_DIFFICULTY + 1 },
  (_, offset) => MIN_DIFFICULTY + offset,
);

/** Values of the generator form, shared with the assistant (AST-04). */
type GeneratorValues = {
  objectives: string;
  skills: string;
  count: number;
  difficulty: number;
  types: ExerciseType[];
  language: Language;
  use_documents: boolean;
};

/** Values planned by Apertus from the class results (STAT-05). */
export interface GeneratorPrefill {
  objectives: string;
  skills: string[];
  difficulty: number;
}

/** Fields filled by a prefill, highlighted until the teacher edits them. */
const PREFILLED_FIELDS: readonly (keyof GeneratorValues)[] = ['objectives', 'skills', 'difficulty'];

/** Props of `GeneratorForm`. */
export interface GeneratorFormProps {
  sessionId: number;
  language: Language;
  onGenerated: () => Promise<void>;
  /** Called when the assistant fills the form, so a parent can show it. */
  onAssisted?: () => void;
  /** Initial values planned by Apertus, shown as filled by it. */
  prefill?: GeneratorPrefill;
}

/**
 * Asks Apertus to write exercises from the teacher's objectives and course
 * documents (GEN-01, GEN-05), then reports what the verifier kept (GEN-02). The
 * assistant can fill the form; the teacher checks it and submits (AST-04).
 *
 * Rendered without a card: the parent provides the frame.
 *
 * @param props - Session, its language (default for the exercises), a reload
 * callback, an optional callback for assistant fills and optional planned values.
 */
export function GeneratorForm({
  sessionId,
  language,
  onGenerated,
  onAssisted,
  prefill,
}: GeneratorFormProps) {
  const { t } = useTranslation();
  const objectivesId = useId();
  const difficultyId = useId();
  const form = useSharedForm<GeneratorValues>(
    SHARED_FORM_IDS.generateExercises,
    () => ({
      objectives: prefill?.objectives ?? '',
      skills: prefill?.skills.join(SKILL_LIST_SEPARATOR) ?? '',
      count: DEFAULT_GENERATED_EXERCISES,
      difficulty: prefill?.difficulty ?? DEFAULT_GENERATED_DIFFICULTY,
      types: [...EXERCISE_TYPES],
      language,
      use_documents: true,
    }),
    { initialAssisted: prefill ? PREFILLED_FIELDS : undefined },
  );
  const { objectives, skills, count, difficulty, types } = form.values;
  const assisted = (name: keyof GeneratorValues) => form.assisted.has(name);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [result, setResult] = useState<GenerationResult | null>(null);
  const [progress, setProgress] = useState<GenerationProgress | null>(null);
  const assistedCount = form.assisted.size;

  useEffect(() => {
    if (assistedCount > 0) onAssisted?.();
  }, [assistedCount, onAssisted]);

  function toggleType(type: ExerciseType) {
    form.setValue(
      'types',
      types.includes(type) ? types.filter((item) => item !== type) : [...types, type],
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
          language: form.values.language,
          use_documents: form.values.use_documents,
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
    <div className="flex flex-col gap-3">
      <p className="text-sm text-slate-500">{t('generator.intro')}</p>
      <form onSubmit={(event) => void handleSubmit(event)} className="flex flex-col gap-3">
        <label htmlFor={objectivesId} className="text-sm font-medium text-slate-700">
          {t('generator.objectives')}
        </label>
        <textarea
          id={objectivesId}
          value={objectives}
          onChange={(event) => form.setValue('objectives', event.target.value)}
          placeholder={t('generator.objectivesPlaceholder')}
          rows={3}
          required
          className={`rounded-lg border border-slate-300 p-3 ${assistedClasses(assisted('objectives'))}`}
        />
        <FormField
          label={t('generator.skills')}
          hint={t('generator.skillsHint')}
          value={skills}
          onChange={(event) => form.setValue('skills', event.target.value)}
          assisted={assisted('skills')}
        />
        <div className="grid grid-cols-2 gap-3">
          <FormField
            label={t('generator.count')}
            type="number"
            min={1}
            max={MAX_GENERATED_EXERCISES}
            value={count}
            onChange={(event) => form.setValue('count', Number(event.target.value))}
            assisted={assisted('count')}
          />
          <div className="flex flex-col gap-1">
            <label htmlFor={difficultyId} className="text-sm font-medium text-slate-700">
              {t('generator.difficulty')}
            </label>
            <select
              id={difficultyId}
              value={difficulty}
              onChange={(event) => form.setValue('difficulty', Number(event.target.value))}
              className={`rounded-lg border border-slate-300 px-3 py-2 ${assisted('difficulty') ? assistedClasses(true) : 'bg-white'}`}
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
          value={form.values.language}
          onChange={(next) => form.setValue('language', next)}
          assisted={assisted('language')}
        />
        <fieldset
          className={`flex flex-wrap gap-4 rounded-lg text-sm ${assistedClasses(assisted('types'))}`}
        >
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
        <label
          className={`flex items-center gap-2 rounded-lg text-sm ${assistedClasses(assisted('use_documents'))}`}
        >
          <input
            type="checkbox"
            checked={form.values.use_documents}
            onChange={(event) => form.setValue('use_documents', event.target.checked)}
          />
          {t('generator.useDocuments')}
        </label>
        <AssistedNotice count={form.assisted.size} />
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
    </div>
  );
}
