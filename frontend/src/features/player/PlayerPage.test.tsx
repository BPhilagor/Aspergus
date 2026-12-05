import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as solvingApi from '../../api/solving';
import * as translationApi from '../../api/translation';
import type { NextExercise, SessionOverview, TranslationStatus } from '../../api/types';
import i18n from '../../i18n';
import { WithAssistant } from '../../test/WithAssistant';
import { PlayerPage } from './PlayerPage';

vi.mock('../../api/solving');
vi.mock('../../api/translation');

const UNTRANSLATED: TranslationStatus = {
  source_language: 'en',
  target_language: 'en',
  needed: false,
  missing: 0,
  failed: 0,
};

const PENDING: NextExercise = {
  done: false,
  total: 1,
  answered: 0,
  correct: 0,
  previous_rounds: [],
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

const START: SessionOverview = {
  total: 1,
  answered: 0,
  correct: 0,
  round_number: 1,
  previous_rounds: [],
  items: [
    {
      position: 0,
      answered: false,
      correct: null,
      attempt_id: 7,
      prompt: null,
      answer: null,
      expected: null,
      explanation: null,
      hints_used: 0,
    },
  ],
};

const ANSWERED: SessionOverview = {
  ...START,
  answered: 1,
  correct: 0,
  items: [
    {
      position: 0,
      answered: true,
      correct: false,
      attempt_id: 7,
      prompt: 'Which is bigger?',
      answer: '1/3',
      expected: '1/2',
      explanation: 'Smaller denominators mean bigger parts.',
      hints_used: 1,
    },
  ],
};

function renderPlayer() {
  render(
    <WithAssistant>
      <MemoryRouter initialEntries={['/sessions/3/play']}>
        <Routes>
          <Route path="/sessions/:sessionId/play" element={<PlayerPage />} />
        </Routes>
      </MemoryRouter>
    </WithAssistant>,
  );
}

describe('PlayerPage', () => {
  beforeEach(async () => {
    vi.resetAllMocks();
    vi.mocked(solvingApi.fetchNextExercise).mockResolvedValue(PENDING);
    vi.mocked(solvingApi.fetchSessionOverview).mockResolvedValue(START);
    vi.mocked(translationApi.fetchSessionTranslation).mockResolvedValue(UNTRANSLATED);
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

  it('lists the round and re-reads an answered exercise', async () => {
    vi.mocked(solvingApi.fetchSessionOverview).mockResolvedValue(ANSWERED);
    renderPlayer();

    expect(await screen.findByRole('button', { name: 'Exercise 1: wrong' })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Exercise 1: wrong' }));
    expect(await screen.findByText('Your answer')).toBeInTheDocument();
    expect(screen.getByText('1/3')).toBeInTheDocument();
    expect(screen.getByText('1/2')).toBeInTheDocument();
    expect(screen.getByText('1 hint used')).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: 'Back to the exercise' }));
    expect(await screen.findByRole('button', { name: 'Show a hint' })).toBeInTheDocument();
  });

  it('restarts mid-round after a confirmation', async () => {
    renderPlayer();
    expect(await screen.findByText('Which is bigger?')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Restart the session' }));
    expect(solvingApi.restartSession).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole('button', { name: 'Confirm' }));
    expect(solvingApi.restartSession).toHaveBeenCalledWith(3);
  });

  it('restarts a finished session and lists the earlier rounds', async () => {
    vi.mocked(solvingApi.fetchNextExercise).mockResolvedValue({
      ...PENDING,
      done: true,
      answered: 1,
      correct: 1,
      exercise: null,
      previous_rounds: [{ number: 1, answered: 1, correct: 0 }],
    });
    vi.mocked(solvingApi.restartSession).mockResolvedValue(PENDING);
    renderPlayer();

    expect(await screen.findByText('Round 1: 0 of 1')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Restart the session' }));
    await userEvent.click(screen.getByRole('button', { name: 'Confirm' }));
    expect(solvingApi.restartSession).toHaveBeenCalledWith(3);
    expect(await screen.findByText('Which is bigger?')).toBeInTheDocument();
  });

  it('explains that a session has no exercise instead of offering a restart', async () => {
    vi.mocked(solvingApi.fetchNextExercise).mockResolvedValue({
      ...PENDING,
      done: true,
      total: 0,
      attempt_id: null,
      exercise: null,
    });
    vi.mocked(solvingApi.fetchSessionOverview).mockResolvedValue({
      ...START,
      total: 0,
      items: [],
    });
    renderPlayer();
    expect(await screen.findByText(/no exercise to solve yet/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Restart the session' })).not.toBeInTheDocument();
  });
});
