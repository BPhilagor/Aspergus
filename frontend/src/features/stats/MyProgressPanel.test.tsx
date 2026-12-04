import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as remediationApi from '../../api/remediation';
import * as sessionsApi from '../../api/sessions';
import * as statsApi from '../../api/stats';
import type { ExerciseSession, MyProgress, Remediation } from '../../api/types';
import i18n from '../../i18n';
import { MyProgressPanel } from './MyProgressPanel';

vi.mock('../../api/remediation');
vi.mock('../../api/sessions');
vi.mock('../../api/stats');

const REVIEW: Remediation = {
  id: 7,
  class_id: 2,
  session_id: 9,
  skills: ['fractions.comparison'],
  reminder: 'Remember',
  sources: [],
  model: 'swiss-ai/apertus-v1.5-70b',
  exercise_count: 3,
  created_at: '2026-12-04T12:00:00Z',
  sent_to_model: [{ role: 'user', content: 'skills' }],
};

const SESSION: ExerciseSession = {
  id: 12,
  class_id: 2,
  title: 'Fractions',
  description: '',
  language: 'fr',
  published: true,
  exercise_count: 2,
  answered: 1,
  round_number: 1,
  best_correct: 1,
};

function progress(sessionId: number | null): MyProgress {
  return {
    student_id: 1,
    display_name: 'Léa',
    answered: 1,
    session_id: sessionId,
    skills: [
      {
        skill: 'fractions.comparison',
        attempts: 1,
        correct: 0,
        success_rate: 0,
        history: [0],
        mastery: 0,
        level: 'weak',
      },
    ],
  };
}

function ReviewProbe() {
  const state = useLocation().state as { sent: unknown[] } | null;
  return <p>review page, {state?.sent.length ?? 0} sent</p>;
}

function renderPanel() {
  render(
    <MemoryRouter initialEntries={['/classes/2']}>
      <Routes>
        <Route path="/classes/:classId" element={<MyProgressPanel classId={2} />} />
        <Route path="/reviews/:remediationId" element={<ReviewProbe />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('MyProgressPanel', () => {
  beforeEach(async () => {
    vi.resetAllMocks();
    await i18n.changeLanguage('en');
    vi.mocked(statsApi.fetchMyStats).mockImplementation(async (_classId, sessionId) =>
      progress(sessionId ?? 12),
    );
    vi.mocked(sessionsApi.fetchSessions).mockResolvedValue([SESSION]);
    vi.mocked(remediationApi.fetchRemediations).mockResolvedValue([REVIEW]);
  });

  it('starts a review of weak skills and opens it with the sent payload', async () => {
    vi.mocked(remediationApi.startRemediation).mockResolvedValue(REVIEW);
    renderPanel();
    expect(await screen.findByRole('link', { name: 'fractions.comparison' })).toHaveAttribute(
      'href',
      '/reviews/7',
    );
    await userEvent.setup().click(screen.getByRole('button', { name: 'Review my gaps' }));
    expect(remediationApi.startRemediation).toHaveBeenCalledWith(2);
    expect(await screen.findByText('review page, 1 sent')).toBeInTheDocument();
  });

  it('defaults to the latest session and can be scoped to another one', async () => {
    renderPanel();
    expect(await screen.findByText('Fractions')).toBeInTheDocument();
    expect(statsApi.fetchMyStats).toHaveBeenCalledWith(2, null);

    await userEvent.setup().selectOptions(screen.getByRole('combobox'), '12');
    expect(statsApi.fetchMyStats).toHaveBeenCalledWith(2, 12);
  });

  it('offers the student their own review sessions', async () => {
    renderPanel();
    const select = await screen.findByRole('combobox');
    expect(select).toHaveTextContent('Review · fractions.comparison');
    await userEvent.setup().selectOptions(select, '9');
    expect(statsApi.fetchMyStats).toHaveBeenCalledWith(2, 9);
    expect(await screen.findByText(/Numbers from the session/)).toBeInTheDocument();
  });
});
