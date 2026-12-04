import { useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useNavigate } from 'react-router';
import { Button } from '../../components/Button';
import { ErrorMessage } from '../../components/ErrorMessage';
import { FormField } from '../../components/FormField';
import { ROUTES } from '../../lib/constants';
import { AuthCard } from './AuthCard';
import { useAuth } from './authContext';

/** Login form (UI-01). */
export function LoginPage() {
  const { t } = useTranslation();
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<unknown>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await login({ email, password });
      void navigate(ROUTES.classes);
    } catch (caught) {
      setError(caught);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthCard title={t('auth.loginTitle')}>
      <form onSubmit={(event) => void handleSubmit(event)} className="flex flex-col gap-4">
        <FormField
          label={t('auth.email')}
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(event) => setEmail(event.target.value)}
        />
        <FormField
          label={t('auth.password')}
          type="password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
        <ErrorMessage error={error} />
        <Button type="submit" disabled={submitting}>
          {t('auth.submitLogin')}
        </Button>
        <Link to={ROUTES.register} className="text-center text-sm text-accent underline">
          {t('auth.noAccount')}
        </Link>
      </form>
    </AuthCard>
  );
}
