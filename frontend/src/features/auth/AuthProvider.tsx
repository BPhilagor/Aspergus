import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import * as authApi from '../../api/auth';
import { ApiError } from '../../api/client';
import type { Language, LoginPayload, RegisterPayload, User } from '../../api/types';
import i18n from '../../i18n';
import { AuthContext, type AuthState } from './authContext';

const HTTP_UNAUTHORIZED = 401;

/**
 * Provides the current user to the app and keeps the UI language in sync
 * with the user's preferred language.
 *
 * @param props.children - The application tree.
 */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const applyUser = useCallback((next: User | null) => {
    setUser(next);
    if (next) void i18n.changeLanguage(next.language);
  }, []);

  useEffect(() => {
    authApi
      .fetchMe()
      .then(applyUser)
      .catch((error: unknown) => {
        if (!(error instanceof ApiError && error.status === HTTP_UNAUTHORIZED)) throw error;
        applyUser(null);
      })
      .finally(() => setLoading(false));
  }, [applyUser]);

  const value = useMemo<AuthState>(
    () => ({
      user,
      loading,
      login: async (payload: LoginPayload) => applyUser(await authApi.login(payload)),
      register: async (payload: RegisterPayload) => applyUser(await authApi.register(payload)),
      logout: async () => {
        await authApi.logout();
        applyUser(null);
      },
      setLanguage: async (language: Language) => {
        const previous = i18n.resolvedLanguage;
        await i18n.changeLanguage(language);
        if (!user) return;
        try {
          applyUser(await authApi.updateLanguage(language));
        } catch (error) {
          await i18n.changeLanguage(previous);
          throw error;
        }
      },
    }),
    [user, loading, applyUser],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
