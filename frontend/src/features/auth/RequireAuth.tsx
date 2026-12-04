import { useTranslation } from 'react-i18next';
import { Navigate, Outlet } from 'react-router';
import { ROUTES } from '../../lib/constants';
import { useAuth } from './authContext';

/** Route guard: renders child routes only for logged-in users. */
export function RequireAuth() {
  const { t } = useTranslation();
  const { user, loading } = useAuth();
  if (loading) return <p className="p-8 text-center text-slate-500">{t('common.loading')}</p>;
  if (!user) return <Navigate to={ROUTES.login} replace />;
  return <Outlet />;
}
