import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as remediationApi from '../../api/remediation';
import * as statsApi from '../../api/stats';
import type { Remediation } from '../../api/types';
import i18n from '../../i18n';
import { MyProgressPanel } from './MyProgressPanel';

vi.mock('../../api/remediation');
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

function ReviewProbe() {
  const state = useLocation().state as { sent: unknown[] } | null;
  return <p>review page, {state?.sent.length ?? 0} sent</p>;
}

describe('MyProgressPanel', () => {
  beforeEach(async () => {
    vi.resetAllMocks();
    await i18n.changeLanguage('en');
    vi.mocked(statsApi.fetchMyStats).mockResolvedValue({
      student_id: 1,
      display_name: 'Léa',
      answered: 1,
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
    });
    vi.mocked(remediationApi.fetchRemediations).mockResolvedValue([REVIEW]);
  });

  it('starts a review of weak skills and opens it with the sent payload', async () => {
    vi.mocked(remediationApi.startRemediation).mockResolvedValue(REVIEW);
    render(
      <MemoryRouter initialEntries={['/classes/2']}>
        <Routes>
          <Route path="/classes/:classId" element={<MyProgressPanel classId={2} />} />
          <Route path="/reviews/:remediationId" element={<ReviewProbe />} />
        </Routes>
      </MemoryRouter>,
    );
    expect(await screen.findByRole('link', { name: 'fractions.comparison' })).toHaveAttribute(
      'href',
      '/reviews/7',
    );
    await userEvent.setup().click(screen.getByRole('button', { name: 'Review my gaps' }));
    expect(remediationApi.startRemediation).toHaveBeenCalledWith(2);
    expect(await screen.findByText('review page, 1 sent')).toBeInTheDocument();
  });
});
