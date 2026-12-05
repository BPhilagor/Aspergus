import { useCallback, useId, useState, type KeyboardEvent } from 'react';
import { useTranslation } from 'react-i18next';
import type { Language } from '../../api/types';
import { GeneratorForm, type GeneratorPrefill } from '../generation/GeneratorForm';
import { SOURCE_TABS, TAB_KEY_STEPS, nextTab, type SourceTab } from './sourceTabs';
import { TemplateEditor } from './TemplateEditor';

/** Translation key of each tab's label. */
const TAB_LABEL_KEYS: Readonly<Record<SourceTab, string>> = {
  generate: 'generator.title',
  add: 'editor.addTitle',
};

/** Props of `ExerciseSourcesPanel`. */
export interface ExerciseSourcesPanelProps {
  sessionId: number;
  language: Language;
  onGenerated: () => Promise<void>;
  onAdd: (templates: unknown[]) => Promise<void>;
  /** Generator values planned by Apertus, if the session comes from a practice plan. */
  prefill?: GeneratorPrefill;
}

/**
 * One card with two tabs to fill a session: generate exercises with Apertus
 * (GEN-01) or add them by hand (SES-02, SES-03). Both tabs stay mounted so a
 * half-filled form survives a tab switch; when the assistant fills the
 * generator, its tab is shown (AST-04).
 *
 * @param props - Session, its language, the reload and add callbacks and an optional prefill.
 */
export function ExerciseSourcesPanel({
  sessionId,
  language,
  onGenerated,
  onAdd,
  prefill,
}: ExerciseSourcesPanelProps) {
  const { t } = useTranslation();
  const baseId = useId();
  const [selected, setSelected] = useState<SourceTab>('generate');
  const tabId = (tab: SourceTab) => `${baseId}-tab-${tab}`;
  const panelId = (tab: SourceTab) => `${baseId}-panel-${tab}`;
  const showGenerator = useCallback(() => setSelected('generate'), []);

  function handleKeyDown(event: KeyboardEvent<HTMLButtonElement>) {
    const step = TAB_KEY_STEPS[event.key];
    if (step === undefined) return;
    event.preventDefault();
    const next = nextTab(selected, step);
    setSelected(next);
    document.getElementById(tabId(next))?.focus();
  }

  return (
    <section className="flex flex-col rounded-2xl bg-white shadow-sm ring-1 ring-slate-200">
      <div
        role="tablist"
        aria-label={t('editor.sourcesLabel')}
        className="flex border-b border-slate-200 px-2"
      >
        {SOURCE_TABS.map((tab) => {
          const active = tab === selected;
          return (
            <button
              key={tab}
              id={tabId(tab)}
              type="button"
              role="tab"
              aria-selected={active}
              aria-controls={panelId(tab)}
              tabIndex={active ? 0 : -1}
              onClick={() => setSelected(tab)}
              onKeyDown={handleKeyDown}
              className={`-mb-px border-b-2 px-4 py-3 font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-accent ${
                active
                  ? 'border-accent text-accent'
                  : 'border-transparent text-slate-500 hover:text-slate-800'
              }`}
            >
              {tab === 'generate' && '✨ '}
              {t(TAB_LABEL_KEYS[tab])}
            </button>
          );
        })}
      </div>
      <div
        id={panelId('generate')}
        role="tabpanel"
        aria-labelledby={tabId('generate')}
        hidden={selected !== 'generate'}
        className="p-6"
      >
        <GeneratorForm
          sessionId={sessionId}
          language={language}
          onGenerated={onGenerated}
          onAssisted={showGenerator}
          prefill={prefill}
        />
      </div>
      <div
        id={panelId('add')}
        role="tabpanel"
        aria-labelledby={tabId('add')}
        hidden={selected !== 'add'}
        className="p-6"
      >
        <TemplateEditor language={language} onAdd={onAdd} />
      </div>
    </section>
  );
}
