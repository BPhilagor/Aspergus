import { useCallback, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { DocumentsPanel } from '../documents/DocumentsPanel';
import { SkillTargetsPanel } from './SkillTargetsPanel';
import {
  addExercises,
  approveExercise,
  updateExercise,
  deleteExercise,
  fetchExercises,
  fetchSession,
  updateSession,
} from '../../api/sessions';
import { feedbackKey, fetchFeedback, indexFeedback } from '../../api/feedback';
import { Button } from '../../components/Button';
import { ErrorMessage } from '../../components/ErrorMessage';
import { classPath } from '../../lib/constants';
import { useAsync } from '../../lib/useAsync';
import { useNumericParam } from '../../lib/useNumericParam';
import { GeneratorForm } from '../generation/GeneratorForm';
import { ExerciseCard } from './ExerciseCard';
import { TemplateEditor } from './TemplateEditor';

/** Teacher's session editor: exercises, add/import, preview and publish (UI-03). */
export function SessionEditorPage() {
  const { t } = useTranslation();
  const sessionId = useNumericParam('sessionId');
  const loadSession = useCallback(() => fetchSession(sessionId), [sessionId]);
  const loadExercises = useCallback(() => fetchExercises(sessionId), [sessionId]);
  const session = useAsync(loadSession);
  const exercises = useAsync(loadExercises);
  const classId = session.data?.class_id;
  const loadFeedback = useCallback(
    () => (classId === undefined ? Promise.resolve([]) : fetchFeedback(classId)),
    [classId],
  );
  const feedback = useAsync(loadFeedback);
  const ratings = indexFeedback(feedback.data ?? []);
  const [actionError, setActionError] = useState<unknown>(null);

  async function handleAdd(templates: unknown[]) {
    await addExercises(sessionId, templates);
    await reloadAll();
  }

  const { reload: reloadExercises } = exercises;
  const { reload: reloadSession } = session;
  const reloadAll = useCallback(async () => {
    await Promise.all([reloadExercises(), reloadSession()]);
  }, [reloadExercises, reloadSession]);

  async function runAction(action: () => Promise<unknown>) {
    setActionError(null);
    try {
      await action();
      await reloadAll();
    } catch (caught) {
      setActionError(caught);
    }
  }

  const handleDelete = (exerciseId: number) => runAction(() => deleteExercise(exerciseId));
  const handleApprove = (exerciseId: number) => runAction(() => approveExercise(exerciseId));

  async function handleEdit(exerciseId: number, template: unknown) {
    await updateExercise(exerciseId, template);
    await reloadAll();
  }

  async function togglePublished() {
    if (!session.data) return;
    setActionError(null);
    try {
      await updateSession(sessionId, { published: !session.data.published });
      await session.reload();
    } catch (caught) {
      setActionError(caught);
    }
  }

  const current = session.data;
  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          {current && (
            <Link to={classPath(current.class_id)} className="text-sm text-accent underline">
              ← {t('editor.backToClass')}
            </Link>
          )}
          <h1 className="text-2xl font-bold">{current?.title ?? t('common.loading')}</h1>
          {current && (
            <p className={current.published ? 'text-green-700' : 'text-amber-700'}>
              {t(current.published ? 'sessions.published' : 'sessions.draft')}
            </p>
          )}
        </div>
        {current && (
          <Button type="button" onClick={() => void togglePublished()}>
            {t(current.published ? 'editor.unpublish' : 'editor.publish')}
          </Button>
        )}
      </header>
      <ErrorMessage error={session.error ?? exercises.error ?? actionError} />
      <SkillTargetsPanel sessionId={sessionId} exercises={exercises.data} />
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="flex flex-col gap-3">
          <h2 className="text-lg font-semibold">{t('editor.exercises')}</h2>
          {exercises.data?.length === 0 && <p className="text-slate-500">{t('editor.empty')}</p>}
          <ol className="flex flex-col gap-3">
            {exercises.data?.map((exercise) => (
              <ExerciseCard
                key={exercise.id}
                exercise={exercise}
                onDelete={handleDelete}
                onApprove={handleApprove}
                onEdit={handleEdit}
                feedback={ratings.get(feedbackKey('exercise', exercise.id))}
              />
            ))}
          </ol>
        </section>
        {current && (
          <div className="flex flex-col gap-6">
            <GeneratorForm
              sessionId={sessionId}
              language={current.language}
              onGenerated={reloadAll}
            />
            <TemplateEditor language={current.language} onAdd={handleAdd} />
            <DocumentsPanel sessionId={sessionId} isTeacher />
          </div>
        )}
      </div>
    </div>
  );
}
