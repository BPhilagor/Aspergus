import { act, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as assistantApi from '../../api/assistant';
import type { AssistantReply, User } from '../../api/types';
import i18n from '../../i18n';
import { AuthContext } from '../auth/authContext';
import { useAssistant } from './assistantContext';
import { AssistantProvider } from './AssistantProvider';
import { SHARED_FORM_IDS } from './formCatalog';
import { useSharedForm } from './useSharedForm';

vi.mock('../../api/assistant');

const STUDENT: User = {
  id: 2,
  email: 's@x.ch',
  display_name: 'Léa',
  role: 'student',
  language: 'fr',
};

const REPLY: AssistantReply = {
  message: {
    id: 9,
    role: 'assistant',
    content: 'C’est parti !',
    page_path: '/classes/1',
    citations: [],
    actions: [],
    model: 'swiss-ai/apertus-v1.5-8b',
    created_at: '2026-12-05T10:00:00Z',
  },
  sources: [],
  sent_to_model: [],
};

/** Shows the current path and sends one message. */
function Probe() {
  const { send } = useAssistant();
  const { pathname } = useLocation();
  return (
    <>
      <p data-testid="path">{pathname}</p>
      <button type="button" onClick={() => void send('Lance la séance')}>
        send
      </button>
    </>
  );
}

/** The review form of the session page, shared with the assistant. */
function ReviewForm() {
  const form = useSharedForm(SHARED_FORM_IDS.reviewGaps, { skills: [] as string[] });
  return <p data-testid="skills">{form.values.skills.join(',')}</p>;
}

function renderApp() {
  render(
    <AuthContext
      value={{
        user: STUDENT,
        loading: false,
        login: vi.fn(),
        register: vi.fn(),
        logout: vi.fn(),
        setLanguage: vi.fn(),
      }}
    >
      <MemoryRouter initialEntries={['/classes/1']}>
        <AssistantProvider>
          <Probe />
          <Routes>
            <Route path="/classes/:classId" element={null} />
            <Route path="/sessions/:sessionId" element={<ReviewForm />} />
          </Routes>
        </AssistantProvider>
      </MemoryRouter>
    </AuthContext>,
  );
}

describe('AssistantProvider', () => {
  beforeEach(async () => {
    vi.resetAllMocks();
    vi.mocked(assistantApi.fetchAssistantMessages).mockResolvedValue([]);
    await i18n.changeLanguage('fr');
  });

  it('sends the page and forms, then navigates and fills the form of the new page', async () => {
    vi.mocked(assistantApi.streamAssistant).mockImplementation((_request, handlers) => {
      handlers.onActions([
        { type: 'navigate', path: '/sessions/4' },
        { type: 'fill_form', form: 'review_gaps', values: { skills: ['fractions.addition'] } },
      ]);
      return Promise.resolve(REPLY);
    });
    renderApp();

    await userEvent.setup().click(screen.getByRole('button', { name: 'send' }));

    expect(screen.getByTestId('path')).toHaveTextContent('/sessions/4');
    expect(screen.getByTestId('skills')).toHaveTextContent('fractions.addition');
    const [request] = vi.mocked(assistantApi.streamAssistant).mock.calls[0] ?? [];
    expect(request?.page).toEqual({ path: '/classes/1', attempt_id: null });
    expect(request?.forms.map((form) => form.id)).toEqual(['join_class', 'review_gaps']);
  });

  it('stays on the page when the navigation targets it', async () => {
    vi.mocked(assistantApi.streamAssistant).mockImplementation((_request, handlers) => {
      handlers.onActions([{ type: 'navigate', path: '/classes/1' }]);
      return Promise.resolve(REPLY);
    });
    renderApp();
    await act(async () => {
      await userEvent.setup().click(screen.getByRole('button', { name: 'send' }));
    });
    expect(screen.getByTestId('path')).toHaveTextContent('/classes/1');
  });
});
