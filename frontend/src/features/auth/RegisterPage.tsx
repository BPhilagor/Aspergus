import { useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useNavigate } from 'react-router';
import type { RegisterPayload, UserRole } from '../../api/types';
import { Button } from '../../components/Button';
import { ErrorMessage } from '../../components/ErrorMessage';
import { FormField } from '../../components/FormField';
import { resolveLanguage } from '../../i18n';
import { MIN_PASSWORD_LENGTH, ROUTES } from '../../lib/constants';
import { AuthCard } from './AuthCard';
import { useAuth } from './authContext';

const ROLES: readonly UserRole[] = ['student', 'teacher'];
const ROLE_LABEL_KEYS: Record<UserRole, string> = {
  student: 'auth.roleStudent',
  teacher: 'auth.roleTeacher',
};

/** Registration form with role selection (UI-01). */
export function RegisterPage() {
  const { t, i18n } = useTranslation();
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState<Omit<RegisterPayload, 'language'>>({
    email: '',
    password: '',
    display_name: '',
    role: 'student',
  });
  const [error, setError] = useState<unknown>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await register({ ...form, language: resolveLanguage(i18n.resolvedLanguage) });
      void navigate(ROUTES.classes);
    } catch (caught) {
      setError(caught);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthCard title={t('auth.registerTitle')}>
      <form onSubmit={(event) => void handleSubmit(event)} className="flex flex-col gap-4">
        <FormField
          label={t('auth.displayName')}
          autoComplete="nickname"
          required
          value={form.display_name}
          onChange={(event) => setForm({ ...form, display_name: event.target.value })}
        />
        <FormField
          label={t('auth.email')}
          type="email"
          autoComplete="email"
          required
          value={form.email}
          onChange={(event) => setForm({ ...form, email: event.target.value })}
        />
        <FormField
          label={t('auth.password')}
          hint={t('auth.passwordHint', { count: MIN_PASSWORD_LENGTH })}
          type="password"
          autoComplete="new-password"
          minLength={MIN_PASSWORD_LENGTH}
          required
          value={form.password}
          onChange={(event) => setForm({ ...form, password: event.target.value })}
        />
        <fieldset className="flex gap-4">
          <legend className="mb-1 text-sm font-medium text-slate-700">{t('auth.role')}</legend>
          {ROLES.map((role) => (
            <label key={role} className="flex items-center gap-2">
              <input
                type="radio"
                name="role"
                value={role}
                checked={form.role === role}
                onChange={() => setForm({ ...form, role })}
              />
              {t(ROLE_LABEL_KEYS[role])}
            </label>
          ))}
        </fieldset>
        <ErrorMessage error={error} />
        <Button type="submit" disabled={submitting}>
          {t('auth.submitRegister')}
        </Button>
        <Link to={ROUTES.login} className="text-center text-sm text-accent underline">
          {t('auth.haveAccount')}
        </Link>
      </form>
    </AuthCard>
  );
}
