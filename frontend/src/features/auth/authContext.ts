import { createContext, useContext } from 'react';
import type { LoginPayload, RegisterPayload, User } from '../../api/types';

/** Value exposed by the authentication provider. */
export interface AuthState {
  /** Current user, or `null` when logged out. */
  user: User | null;
  /** `true` until the initial session check is done. */
  loading: boolean;
  login: (payload: LoginPayload) => Promise<void>;
  register: (payload: RegisterPayload) => Promise<void>;
  logout: () => Promise<void>;
}

/** React context holding the authentication state. */
export const AuthContext = createContext<AuthState | null>(null);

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
