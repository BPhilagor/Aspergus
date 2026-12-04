import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as solvingApi from '../../api/solving';
import * as tutorApi from '../../api/tutor';
import type { NextExercise } from '../../api/types';
import i18n from '../../i18n';
import { PlayerPage } from './PlayerPage';

vi.mock('../../api/solving');
vi.mock('../../api/tutor');

const PENDING: NextExercise = {
  done: false,
  total: 1,
  answered: 0,
  correct: 0,
  attempt_id: 7,
  position: 0,
  hints_used: 0,
  revealed_hints: [],
  exercise: {
    type: 'mcq',
    skill: 'fractions.comparison',
    difficulty: 1,
    language: 'en',
    prompt: 'Which is bigger?',
    values: {},
    options: [
      { id: 'a', text: '1/2' },
      { id: 'b', text: '1/3' },
    ],
    unit: null,
    widget: null,
    hint_count: 1,
  },
};

function renderPlayer() {
  render(
    <MemoryRouter initialEntries={['/sessions/3/play']}>
      <Routes>
        <Route path="/sessions/:sessionId/play" element={<PlayerPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('PlayerPage', () => {
  beforeEach(async () => {
    vi.resetAllMocks();
    vi.mocked(tutorApi.fetchTutorMessages).mockResolvedValue([]);
    await i18n.changeLanguage('en');
  });

  it('solves an exercise with a hint and reaches the end of the session', async () => {
    vi.mocked(solvingApi.fetchNextExercise)
      .mockResolvedValueOnce(PENDING)
      .mockResolvedValueOnce({ ...PENDING, done: true, answered: 1, exercise: null });
    vi.mocked(solvingApi.revealHint).mockResolvedValue({
      hint: 'Compare the parts',
      hints_used: 1,
      remaining: 0,
    });
    vi.mocked(solvingApi.submitAnswer).mockResolvedValue({
      correct: false,
      expected: '1/2',
      explanation: 'Smaller denominators mean bigger parts.',
      misconception: 'fractions.bigger_denominator',
    });
    renderPlayer();

    expect(await screen.findByText('Which is bigger?')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Show a hint' }));
    expect(await screen.findByText(/Compare the parts/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Show a hint' })).not.toBeInTheDocument();

    await userEvent.click(screen.getByLabelText('1/3'));
    await userEvent.click(screen.getByRole('button', { name: 'Check' }));
    expect(solvingApi.submitAnswer).toHaveBeenCalledWith(7, 'b');
    expect(await screen.findByText('The right answer was: 1/2')).toBeInTheDocument();
    expect(solvingApi.fetchNextExercise).toHaveBeenCalledWith(3);

    await userEvent.click(screen.getByRole('button', { name: 'Continue' }));
    expect(await screen.findByText('Session complete!')).toBeInTheDocument();
  });
});
