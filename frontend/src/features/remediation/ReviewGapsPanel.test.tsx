import { act, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as remediationApi from '../../api/remediation';
import type { Remediation, SkillStat } from '../../api/types';
import i18n from '../../i18n';
import { stubAssistant } from '../../test/stubAssistant';
import { WithAssistant } from '../../test/WithAssistant';
import type { RegisteredForm } from '../assistant/assistantContext';
import { gapSkills } from './gaps';
import { ReviewGapsPanel } from './ReviewGapsPanel';

vi.mock('../../api/remediation');

const REVIEW: Remediation = {
  id: 7,
  class_id: 2,
  session_id: 9,
  source_session_id: 12,
  skills: ['fractions.comparison'],
  reminder: 'Remember',
  sources: [],
  model: 'swiss-ai/apertus-v1.5-70b',
  exercise_count: 3,
  created_at: '2026-12-04T12:00:00Z',
  sent_to_model: [{ role: 'user', content: 'skills' }],
};

function stat(skill: string, level: SkillStat['level']): SkillStat {
  const mastery = level === 'mastered' ? 1 : 0;
  return {
    skill,
    attempts: 1,
    correct: mastery,
    success_rate: mastery,
    required: 1,
    history: [mastery],
    mastery,
    level,
  };
}

const MIXED = [
  stat('fractions.addition', 'mastered'),
  stat('fractions.comparison', 'weak'),
  stat('fractions.simplify', 'developing'),
];

function ReviewProbe() {
  const state = useLocation().state as { sent: unknown[] } | null;
  return <p>review page, {state?.sent.length ?? 0} sent</p>;
}

function renderPanel(skills: SkillStat[], state = stubAssistant()) {
  render(
    <WithAssistant state={state}>
      <MemoryRouter initialEntries={['/sessions/12']}>
        <Routes>
          <Route
            path="/sessions/:sessionId"
            element={<ReviewGapsPanel sessionId={12} skills={skills} />}
          />
          <Route path="/reviews/:remediationId" element={<ReviewProbe />} />
        </Routes>
      </MemoryRouter>
    </WithAssistant>,
  );
}

describe('ReviewGapsPanel', () => {
  beforeEach(async () => {
    vi.resetAllMocks();
    await i18n.changeLanguage('en');
    vi.mocked(remediationApi.fetchRemediations).mockResolvedValue([REVIEW]);
  });

  it('keeps only the skills not mastered', () => {
    expect(gapSkills(MIXED)).toEqual(['fractions.comparison', 'fractions.simplify']);
  });

  it('reviews the chosen skills and opens the review with the sent payload', async () => {
    vi.mocked(remediationApi.startRemediation).mockResolvedValue(REVIEW);
    renderPanel(MIXED);
    expect(await screen.findByRole('link', { name: 'fractions.comparison' })).toHaveAttribute(
      'href',
      '/reviews/7',
    );
    expect(screen.queryByRole('checkbox', { name: 'fractions.addition' })).toBeNull();
    const user = userEvent.setup();
    await user.click(screen.getByRole('checkbox', { name: 'fractions.simplify' }));
    await user.click(screen.getByRole('button', { name: 'Review my gaps' }));
    expect(remediationApi.startRemediation).toHaveBeenCalledWith(12, ['fractions.comparison']);
    expect(await screen.findByText('review page, 1 sent')).toBeInTheDocument();
  });

  it('starts the review the assistant submits, with the skills not mastered only', async () => {
    vi.mocked(remediationApi.startRemediation).mockResolvedValue(REVIEW);
    const registered: RegisteredForm[] = [];
    renderPanel(
      MIXED,
      stubAssistant({
        registerForm: (form) => {
          registered.push(form);
          return () => undefined;
        },
      }),
    );
    expect(registered[0]?.describe()[0]?.options).toEqual([
      'fractions.comparison',
      'fractions.simplify',
    ]);
    act(() => registered[0]?.fill({ skills: ['fractions.simplify', 'fractions.addition'] }, true));
    expect(remediationApi.startRemediation).toHaveBeenCalledWith(12, ['fractions.simplify']);
    expect(await screen.findByText('review page, 1 sent')).toBeInTheDocument();
  });

  it('is disabled when no skill is selected', async () => {
    renderPanel(MIXED);
    const user = userEvent.setup();
    await user.click(screen.getByRole('checkbox', { name: 'fractions.comparison' }));
    await user.click(screen.getByRole('checkbox', { name: 'fractions.simplify' }));
    expect(screen.getByRole('button', { name: 'Review my gaps' })).toBeDisabled();
  });

  it('is greyed out when every skill is mastered', () => {
    renderPanel([stat('fractions.addition', 'mastered')]);
    expect(screen.getByRole('button', { name: 'Review my gaps' })).toBeDisabled();
    expect(screen.getByText(/You master every skill of this session/)).toBeInTheDocument();
  });
});
