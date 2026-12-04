import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { Exercise, Feedback } from '../../api/types';
import { FeedbackControls } from '../feedback/FeedbackControls';
import { ExerciseEditForm } from './ExerciseEditForm';
import { ExercisePreviewPanel } from './ExercisePreviewPanel';
import { isParametric } from './simpleTemplate';

/** Props of `ExerciseCard`. */
export interface ExerciseCardProps {
  exercise: Exercise;
  onDelete: (exerciseId: number) => Promise<void>;
  onApprove: (exerciseId: number) => Promise<void>;
  onEdit: (exerciseId: number, template: unknown) => Promise<void>;
  /** The teacher's previous rating, for generated exercises (FB-01). */
  feedback?: Feedback;
}

/**
 * One exercise in the session editor, with preview, approve (generated
 * exercises, GEN-04) and delete actions.
 *
 * Generated exercises can also be rated (FB-01).
 *
 * @param props - The exercise, its handlers (delete, approve, edit) and its rating.
 */
export function ExerciseCard({
  exercise,
  onDelete,
  onApprove,
  onEdit,
  feedback,
}: ExerciseCardProps) {
  const { t } = useTranslation();
  const [previewing, setPreviewing] = useState(false);
  const [editing, setEditing] = useState(false);
  const { template } = exercise;
  return (
    <li className="flex flex-col gap-2 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
      <div className="flex flex-wrap items-baseline gap-2 text-sm">
        <span className="font-mono text-slate-400">#{exercise.position + 1}</span>
        <span className="rounded bg-slate-100 px-2 py-0.5">
          {t(`editor.type.${template.type}`)}
        </span>
        <span className="font-mono text-slate-600">{template.skill}</span>
        <span className="text-slate-500">
          {t('editor.difficulty', { level: template.difficulty })}
        </span>
        {exercise.origin === 'llm' && (
          <span className="rounded bg-red-50 px-2 py-0.5 text-accent">
            ✨ {t('editor.generatedBy')}
          </span>
        )}
        {!exercise.validated && (
          <span className="rounded bg-amber-100 px-2 py-0.5 text-amber-800">
            {t('editor.needsReview')}
          </span>
        )}
      </div>
      <p>{template.prompt}</p>
      <div className="flex gap-4 text-sm">
        <button
          type="button"
          aria-expanded={previewing}
          onClick={() => setPreviewing(!previewing)}
          className="text-accent underline"
        >
          {t(previewing ? 'editor.hidePreview' : 'editor.preview')}
        </button>
        {!exercise.validated && (
          <button
            type="button"
            onClick={() => void onApprove(exercise.id)}
            className="font-medium text-green-700 underline"
          >
            {t('editor.approve')}
          </button>
        )}
        <button
          type="button"
          aria-expanded={editing}
          onClick={() => setEditing(!editing)}
          className="text-accent underline"
        >
          {t('editor.edit')}
        </button>
        <button
          type="button"
          onClick={() => void onDelete(exercise.id)}
          className="text-slate-500 underline hover:text-red-700"
        >
          {t('editor.delete')}
        </button>
      </div>
      {previewing && (
        <ExercisePreviewPanel exerciseId={exercise.id} parametric={isParametric(template)} />
      )}
      {editing && (
        <ExerciseEditForm
          template={template}
          onCancel={() => setEditing(false)}
          onSave={async (edited) => {
            await onEdit(exercise.id, edited);
            setEditing(false);
          }}
        />
      )}
      {exercise.origin === 'llm' && (
        <FeedbackControls
          key={feedback?.id ?? 0}
          kind="exercise"
          targetId={exercise.id}
          initial={feedback}
        />
      )}
    </li>
  );
}
