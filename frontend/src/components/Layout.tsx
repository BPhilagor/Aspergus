import { useTranslation } from 'react-i18next';
import { NavLink, Outlet, useNavigate } from 'react-router';
import { AssistantDock } from '../features/assistant/AssistantDock';
import { AssistantProvider } from '../features/assistant/AssistantProvider';
import { useAuth } from '../features/auth/authContext';
import { ROUTES } from '../lib/constants';
import { LanguageSwitcher } from './LanguageSwitcher';

/** Page shell for logged-in users: header with navigation and logout, and the global assistant. */
export function Layout() {
  const { t } = useTranslation();
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  async function handleLogout() {
    await logout();
    void navigate(ROUTES.login);
  }

  return (
    <AssistantProvider>
      <div className="min-h-screen pb-20">
        <header className="border-b border-slate-200 bg-white">
          <nav className="mx-auto flex max-w-5xl items-center gap-6 px-4 py-3">
            <span className="font-bold text-accent">{t('app.name')}</span>
            <NavLink to={ROUTES.classes} className="text-sm font-medium hover:text-accent">
              {t('nav.classes')}
            </NavLink>
            <div className="ml-auto flex items-center gap-4">
              <span className="text-sm text-slate-500">{user?.display_name}</span>
              <LanguageSwitcher />
              <button
                type="button"
                onClick={() => void handleLogout()}
                className="text-sm text-slate-600 underline hover:text-accent"
              >
                {t('nav.logout')}
              </button>
            </div>
          </nav>
        </header>
        <main className="mx-auto max-w-5xl px-4 py-8">
          <Outlet />
        </main>
        <AssistantDock />
      </div>
    </AssistantProvider>
  );
}
