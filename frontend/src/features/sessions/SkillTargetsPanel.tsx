import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { fetchSkillTargets, saveSkillTargets } from '../../api/sessions';
import type { Exercise } from '../../api/types';
import { Button } from '../../components/Button';
import { ErrorMessage } from '../../components/ErrorMessage';
import { useAsync } from '../../lib/useAsync';
import { AssistedNotice } from '../assistant/AssistantDock';
import { assistedClasses } from '../assistant/assisted';
import { catalogFields, SHARED_FORM_IDS } from '../assistant/formCatalog';
import { useSharedForm } from '../assistant/useSharedForm';
import { changedTargets, MAX_REQUIRED_ATTEMPTS, MIN_REQUIRED_ATTEMPTS } from './skillTargets';

interface SkillTargetsPanelProps {
  sessionId: number;
  /** Exercises of the session; the table reloads when they change. */
  exercises: Exercise[] | null;
}

/**
 * Summary of the skills of a session (D-59): for each one, the validated
 * exercises it has and how many attempts a student needs to validate it. The
 * assistant can propose the numbers; the teacher saves them (AST-04).
 *
 * @param props - Session and its exercises.
 */
export function SkillTargetsPanel({ sessionId, exercises }: SkillTargetsPanelProps) {
  const { t } = useTranslation();
  const load = useCallback(() => fetchSkillTargets(sessionId), [sessionId]);
  const targets = useAsync(load);
  const skills = (targets.data ?? []).map((target) => target.skill);
  const form = useSharedForm<{ required: Record<string, number> }>(
    SHARED_FORM_IDS.skillTargets,
    { required: {} },
    {
      describe: () =>
        catalogFields(SHARED_FORM_IDS.skillTargets).map((field) => ({ ...field, options: skills })),
    },
  );
  const draft = form.values.required;
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const { reload } = targets;

  useEffect(() => {
    if (exercises) void reload();
  }, [exercises, reload]);

  const changes = changedTargets(targets.data ?? [], draft);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await saveSkillTargets(sessionId, changes);
      form.reset({ required: {} });
      await reload();
    } catch (caught) {
      setError(caught);
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="flex flex-col gap-3 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
      <h2 className="text-lg font-semibold">{t('skillTargets.title')}</h2>
      <p className="text-sm text-slate-500">{t('skillTargets.help')}</p>
      <ErrorMessage error={targets.error ?? error} />
      {targets.data?.length === 0 && (
        <p className="text-sm text-slate-500">{t('skillTargets.empty')}</p>
      )}
      {targets.data && targets.data.length > 0 && (
        <form onSubmit={(event) => void handleSubmit(event)} className="flex flex-col gap-3">
          <table className="w-full text-left text-sm">
            <thead className="text-slate-600">
              <tr>
                <th scope="col" className="py-1 font-medium">
                  {t('skillTargets.skill')}
                </th>
                <th scope="col" className="py-1 text-right font-medium">
                  {t('skillTargets.exercises')}
                </th>
                <th scope="col" className="py-1 pl-3 text-right font-medium">
                  {t('skillTargets.required')}
                </th>
              </tr>
            </thead>
            <tbody>
              {targets.data.map((target) => (
                <tr key={target.skill} className="border-t border-slate-100">
                  <th scope="row" className="py-1 font-mono font-normal wrap-anywhere">
                    {target.skill}
                  </th>
                  <td className="py-1 text-right tabular-nums">{target.exercise_count}</td>
                  <td className="py-1 pl-3 text-right">
                    <input
                      type="number"
                      min={MIN_REQUIRED_ATTEMPTS}
                      max={MAX_REQUIRED_ATTEMPTS}
                      required
                      aria-label={t('skillTargets.requiredFor', { skill: target.skill })}
                      value={draft[target.skill] ?? target.required}
                      onChange={(event) =>
                        form.setValue('required', {
                          ...draft,
                          [target.skill]: event.target.valueAsNumber,
                        })
                      }
                      className={`w-20 rounded-lg border border-slate-300 px-2 py-1 text-right ${assistedClasses(form.assisted.has('required') && target.skill in draft)}`}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <AssistedNotice count={form.assisted.size} />
          <Button type="submit" disabled={saving || changes.length === 0} className="self-end">
            {t(saving ? 'skillTargets.saving' : 'skillTargets.save')}
          </Button>
        </form>
      )}
    </section>
  );
}
