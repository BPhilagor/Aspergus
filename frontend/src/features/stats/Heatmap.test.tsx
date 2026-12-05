import { render, screen, within } from '@testing-library/react';
import { beforeEach, describe, expect, it } from 'vitest';
import type { SkillStat, StudentStats } from '../../api/types';
import i18n from '../../i18n';
import { Heatmap } from './Heatmap';

const stat = (skill: string, mastery: number, level: SkillStat['level']): SkillStat => ({
  skill,
  attempts: 2,
  correct: 1,
  success_rate: 0.5,
  mastery,
  level,
  required: 5,
  history: [0, 0.7, 1],
});

const STUDENTS: StudentStats[] = [
  { student_id: 1, display_name: 'Léa', answered: 2, skills: [stat('a', 0.25, 'weak')] },
  { student_id: 2, display_name: 'Noah', answered: 0, skills: [] },
];

describe('Heatmap', () => {
  beforeEach(async () => {
    await i18n.changeLanguage('en');
  });

  it('shows one row per student with values as text', () => {
    render(<Heatmap skills={[stat('a', 0.25, 'weak')]} students={STUDENTS} />);
    const lea = screen.getByRole('row', { name: /Léa/ });
    expect(within(lea).getByText('25 %')).toHaveAttribute('title', '1/2 correct');
    const noah = screen.getByRole('row', { name: /Noah/ });
    expect(within(noah).getByText('–')).toBeInTheDocument();
    expect(screen.getByText('To review')).toBeInTheDocument();
    const bars = within(lea).getByRole('img', {
      name: '3 of 5 required attempts done, oldest first: wrong, correct with hints, correct',
    });
    expect(bars.children).toHaveLength(5);
    expect(bars.querySelectorAll('.bg-slate-300')).toHaveLength(2);
    expect(screen.getByText('5 attempts to validate')).toBeInTheDocument();
  });
});
