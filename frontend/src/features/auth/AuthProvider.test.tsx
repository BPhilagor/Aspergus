import { act, render, screen } from '@testing-library/react';
import { useEffect } from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as authApi from '../../api/auth';
import type { User } from '../../api/types';
import i18n from '../../i18n';
import { useAuth, type AuthState } from './authContext';
import { AuthProvider } from './AuthProvider';

vi.mock('../../api/auth');

const LEA: User = { id: 2, email: 'l@x.ch', display_name: 'Léa', role: 'student', language: 'fr' };

/** Holds the auth state seen by the probe, for the test. */
const seen: { auth: AuthState | null } = { auth: null };

/** Exposes the auth state to the test. */
function Probe() {
  const auth = useAuth();
  useEffect(() => {
    seen.auth = auth;
  });
  return <p>{auth.user?.language ?? 'none'}</p>;
}

describe('AuthProvider language', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(authApi.fetchMe).mockResolvedValue(LEA);
  });

  it('stores the chosen language in the account, so it survives a reload', async () => {
    vi.mocked(authApi.updateLanguage).mockResolvedValue({ ...LEA, language: 'de' });
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );
    await screen.findByText('fr');

    await act(() => seen.auth?.setLanguage('de') ?? Promise.resolve());

    expect(authApi.updateLanguage).toHaveBeenCalledWith('de');
    expect(screen.getByText('de')).toBeInTheDocument();
    expect(i18n.resolvedLanguage).toBe('de');
  });

  it('goes back to the previous language when it cannot be stored', async () => {
    vi.mocked(authApi.updateLanguage).mockRejectedValue(new Error('offline'));
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );
    await screen.findByText('fr');

    await act(async () => {
      await expect(seen.auth?.setLanguage('it')).rejects.toThrow('offline');
    });

    expect(i18n.resolvedLanguage).toBe('fr');
    expect(screen.getByText('fr')).toBeInTheDocument();
  });
});
