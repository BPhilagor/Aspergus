import { render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as translationApi from '../../api/translation';
import type { Language, TranslationStatus, User } from '../../api/types';
import i18n from '../../i18n';
import { AuthContext, type AuthState } from '../auth/authContext';
import { CourseTranslationGate } from './CourseTranslationGate';
import { shouldTranslate } from './useCourseTranslation';

vi.mock('../../api/translation');

const MISSING: TranslationStatus = {
  source_language: 'de',
  target_language: 'fr',
  needed: true,
  missing: 3,
  failed: 0,
};

describe('CourseTranslationGate', () => {
  beforeEach(async () => {
    vi.resetAllMocks();
    await i18n.changeLanguage('fr');
  });

  it('translates only when the reader needs it and texts are missing', () => {
    expect(shouldTranslate(MISSING)).toBe(true);
    expect(shouldTranslate({ ...MISSING, missing: 0 })).toBe(false);
    expect(shouldTranslate({ ...MISSING, needed: false })).toBe(false);
  });

  it('explains the wait while Apertus translates, then shows the translated course', async () => {
    let finish: (status: TranslationStatus) => void = () => undefined;
    vi.mocked(translationApi.fetchSessionTranslation).mockResolvedValue(MISSING);
    vi.mocked(translationApi.translateSession).mockReturnValue(
      new Promise((resolve) => {
        finish = resolve;
      }),
    );
    render(
      <CourseTranslationGate sessionId={4}>
        <p>course</p>
      </CourseTranslationGate>,
    );

    expect(
      await screen.findByText('Apertus traduit ce cours : Allemand → Français'),
    ).toBeInTheDocument();
    expect(screen.getByText(/première ouverture/)).toBeInTheDocument();
    expect(screen.queryByText('course')).toBeNull();
    finish({ ...MISSING, missing: 0 });
    expect(await screen.findByText('course')).toBeInTheDocument();
    expect(
      screen.getByText(/Traduit automatiquement par Apertus depuis : Allemand/),
    ).toBeInTheDocument();
    expect(translationApi.translateSession).toHaveBeenCalledWith(4);
  });

  it('shows the course at once when nothing is missing, and the original on error', async () => {
    vi.mocked(translationApi.fetchSessionTranslation).mockResolvedValueOnce({
      ...MISSING,
      missing: 0,
    });
    const { unmount } = render(
      <CourseTranslationGate sessionId={4}>
        <p>course</p>
      </CourseTranslationGate>,
    );
    expect(await screen.findByText('course')).toBeInTheDocument();
    expect(translationApi.translateSession).not.toHaveBeenCalled();
    unmount();

    vi.mocked(translationApi.fetchSessionTranslation).mockRejectedValueOnce(new Error('down'));
    render(
      <CourseTranslationGate sessionId={4}>
        <p>original</p>
      </CourseTranslationGate>,
    );
    expect(await screen.findByText('original')).toBeInTheDocument();
  });

  it('reloads the course in the new language when the user changes it', async () => {
    vi.mocked(translationApi.fetchSessionTranslation).mockResolvedValue({ ...MISSING, missing: 0 });
    const user: User = {
      id: 1,
      email: 'a@x.ch',
      display_name: 'A',
      role: 'student',
      language: 'fr',
    };
    const auth = (language: Language): AuthState => ({
      user: { ...user, language },
      loading: false,
      login: vi.fn(),
      register: vi.fn(),
      logout: vi.fn(),
      setLanguage: vi.fn(),
    });
    const view = (language: Language) => (
      <AuthContext value={auth(language)}>
        <CourseTranslationGate sessionId={4}>
          <p>course</p>
        </CourseTranslationGate>
      </AuthContext>
    );
    const { rerender } = render(view('fr'));
    await screen.findByText('course');

    rerender(view('de'));

    await vi.waitFor(() => expect(translationApi.fetchSessionTranslation).toHaveBeenCalledTimes(2));
  });
});
