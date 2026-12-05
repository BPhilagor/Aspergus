import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it } from 'vitest';
import type { SessionProgress } from '../../api/types';
import i18n from '../../i18n';
import { MyProgressPanel } from './MyProgressPanel';

const PROGRESS: SessionProgress = {
  session_id: 12,
  status: 'to_review',
  answered: 3,
  skills: [
    {
      skill: 'fractions.addition',
      attempts: 2,
      correct: 2,
      success_rate: 1,
      required: 1,
      history: [1, 1],
      mastery: 1,
      level: 'mastered',
    },
    {
      skill: 'fractions.comparison',
      attempts: 1,
      correct: 0,
      success_rate: 0,
      required: 1,
      history: [0],
      mastery: 0,
      level: 'weak',
    },
  ],
  stages: [
    { kind: 'round', number: 1 },
    { kind: 'review', number: 1 },
  ],
  evolution: [
    { skill: 'fractions.addition', mastery: [1, 1] },
    { skill: 'fractions.comparison', mastery: [null, 0] },
  ],
};

describe('MyProgressPanel', () => {
  beforeEach(async () => {
    await i18n.changeLanguage('en');
  });

  it('shows the mastery bars and the evolution chart with its table view', async () => {
    render(<MyProgressPanel progress={PROGRESS} />);
    expect(screen.getAllByRole('meter')).toHaveLength(2);
    expect(screen.getByRole('img', { name: /Mastery of each skill/ })).toBeInTheDocument();

    await userEvent.setup().click(screen.getByText('Show as a table'));
    const rows = screen.getAllByRole('row');
    expect(rows.map((row) => row.textContent)).toEqual([
      'SkillSessionReview 1',
      'fractions.addition100 %100 %',
      'fractions.comparison0 %',
    ]);
  });

  it('reads the values of a stage with the arrow keys', async () => {
    render(<MyProgressPanel progress={PROGRESS} />);
    const user = userEvent.setup();
    await user.tab();
    await user.keyboard('{ArrowLeft}');
    const tooltip = screen.getByText('Session', { selector: 'p' }).parentElement;
    expect(tooltip).toHaveTextContent('fractions.addition100 %');
    expect(tooltip).not.toHaveTextContent('fractions.comparison');
    await user.keyboard('{ArrowRight}');
    expect(screen.getByText('Review 1', { selector: 'p' })).toBeInTheDocument();
  });

  it('invites the student to solve exercises before any answer', () => {
    render(
      <MyProgressPanel
        progress={{ ...PROGRESS, answered: 0, skills: [], stages: [], evolution: [] }}
      />,
    );
    expect(screen.getByText(/Solve exercises to see your progress/)).toBeInTheDocument();
    expect(screen.queryByRole('img')).not.toBeInTheDocument();
  });
});
