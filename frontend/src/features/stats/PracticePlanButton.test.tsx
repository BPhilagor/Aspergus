import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as statsApi from '../../api/stats';
import type { PracticePlan } from '../../api/types';
import i18n from '../../i18n';
import { readPracticePlan } from '../sessions/practicePlanState';
import { PracticePlanButton } from './PracticePlanButton';

vi.mock('../../api/stats');

const PLAN: PracticePlan = {
  title: 'Fractions',
  objectives: 'Compare fractions.',
  skills: ['fractions.comparison'],
  difficulty: 2,
  rationale: 'Weakest skill.',
  session_id: 9,
  language: 'fr',
  source_session_id: 1,
  model: 'swiss-ai/apertus-v1.5-70b',
  prompt_version: 'practice_plan@1',
  sent_to_model: [],
};

/** Shows the objectives of the plan received by the editor route. */
function EditorProbe() {
  return <p>{readPracticePlan(useLocation().state, PLAN.session_id)?.objectives}</p>;
}

function renderButton() {
  render(
    <MemoryRouter initialEntries={['/dashboard']}>
      <Routes>
        <Route path="/dashboard" element={<PracticePlanButton classId={4} sessionId={1} />} />
        <Route path="/sessions/:sessionId/edit" element={<EditorProbe />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('PracticePlanButton', () => {
  beforeEach(async () => {
    vi.resetAllMocks();
    await i18n.changeLanguage('en');
  });

  it('plans from the shown session and opens the draft with the plan', async () => {
    vi.mocked(statsApi.planPracticeSession).mockResolvedValue(PLAN);
    renderButton();
    await userEvent.click(screen.getByRole('button', { name: /Create a practice session/ }));
    expect(statsApi.planPracticeSession).toHaveBeenCalledWith(4, 1);
    expect(await screen.findByText('Compare fractions.')).toBeInTheDocument();
  });

  it('stays on the dashboard and shows the error when planning fails', async () => {
    vi.mocked(statsApi.planPracticeSession).mockRejectedValue(
      new ApiError(422, { code: 'invalid_input', message: 'No answers', details: [] }),
    );
    renderButton();
    await userEvent.click(screen.getByRole('button', { name: /Create a practice session/ }));
    expect(await screen.findByRole('alert')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Create a practice session/ })).toBeEnabled();
  });
});
