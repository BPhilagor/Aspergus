import { useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import type { Language, SessionCreatePayload } from '../../api/types';
import { Button } from '../../components/Button';
import { ErrorMessage } from '../../components/ErrorMessage';
import { FormField } from '../../components/FormField';
import { LanguageSelect } from '../../components/LanguageSelect';
import { resolveLanguage } from '../../i18n';

/**
 * Form creating a session in a class (SES-01).
 *
 * @param props.onCreate - Called with the payload; errors are shown inline.
 */
export function CreateSessionForm({
  onCreate,
}: {
  onCreate: (payload: SessionCreatePayload) => Promise<void>;
}) {
  const { t, i18n } = useTranslation();
  const [title, setTitle] = useState('');
  const [language, setLanguage] = useState<Language>(resolveLanguage(i18n.resolvedLanguage));
  const [error, setError] = useState<unknown>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await onCreate({ title: title.trim(), language });
      setTitle('');
    } catch (caught) {
      setError(caught);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
      <h2 className="mb-4 text-lg font-semibold">{t('sessions.createTitle')}</h2>
      <form onSubmit={(event) => void handleSubmit(event)} className="flex flex-col gap-3">
        <FormField
          label={t('sessions.titleLabel')}
          required
          value={title}
          onChange={(event) => setTitle(event.target.value)}
        />
        <LanguageSelect
          label={t('sessions.languageLabel')}
          value={language}
          onChange={setLanguage}
        />
        <ErrorMessage error={error} />
        <Button type="submit" disabled={submitting || title.trim() === ''}>
          {t('sessions.create')}
        </Button>
      </form>
    </section>
  );
}
