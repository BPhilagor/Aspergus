import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import i18n from '../../i18n';
import { AuthContext, type AuthState } from './authContext';
import { LoginPage } from './LoginPage';

function renderWithAuth(login: AuthState['login']) {
  const state: AuthState = {
    user: null,
    loading: false,
    login,
    register: vi.fn(),
    logout: vi.fn(),
    setLanguage: vi.fn(),
  };
  render(
    <AuthContext.Provider value={state}>
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>
    </AuthContext.Provider>,
  );
}

describe('LoginPage', () => {
  beforeEach(async () => {
    await i18n.changeLanguage('en');
  });

  it('submits the typed credentials', async () => {
    const login = vi.fn(() => Promise.resolve());
    renderWithAuth(login);
    await userEvent.type(screen.getByLabelText('Email'), 'a@b.ch');
    await userEvent.type(screen.getByLabelText('Password'), 'password123');
    await userEvent.click(screen.getByRole('button', { name: 'Log in' }));
    expect(login).toHaveBeenCalledWith({ email: 'a@b.ch', password: 'password123' });
  });

  it('shows a translated error when the credentials are wrong', async () => {
    const error = new ApiError(401, { code: 'invalid_credentials', message: '', details: [] });
    renderWithAuth(vi.fn(() => Promise.reject(error)));
    await userEvent.type(screen.getByLabelText('Email'), 'a@b.ch');
    await userEvent.type(screen.getByLabelText('Password'), 'bad');
    await userEvent.click(screen.getByRole('button', { name: 'Log in' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Wrong email or password.');
  });
});
