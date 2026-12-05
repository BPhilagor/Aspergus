import { createContext, useContext } from 'react';
import type { Language, LoginPayload, RegisterPayload, User } from '../../api/types';

/** Value exposed by the authentication provider. */
export interface AuthState {
  /** Current user, or `null` when logged out. */
  user: User | null;
  /** `true` until the initial session check is done. */
  loading: boolean;
  login: (payload: LoginPayload) => Promise<void>;
  register: (payload: RegisterPayload) => Promise<void>;
  logout: () => Promise<void>;
  /**
   * Changes the UI language at once and stores it in the account (the model
   * replies and translated courses follow it); reverts when storing fails.
   */
  setLanguage: (language: Language) => Promise<void>;
}

/** React context holding the authentication state. */
export const AuthContext = createContext<AuthState | null>(null);

/**
 * Reads the stored language of the logged-in user, without requiring a provider.
 * Content in the user's language (translated courses) reloads when it changes.
 *
 * @returns The user's language, or `null` when nobody is logged in.
 */
export function useUserLanguage(): Language | null {
  return useContext(AuthContext)?.user?.language ?? null;
}

/**
 * Reads the authentication state.
 *
 * @returns The current authentication state.
 * @throws {Error} When used outside of `AuthProvider`.
 */
export function useAuth(): AuthState {
  const state = useContext(AuthContext);
  if (state === null) throw new Error('useAuth must be used inside AuthProvider');
  return state;
}
