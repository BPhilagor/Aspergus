import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { PublicExercise } from '../../api/types';
import i18n from '../../i18n';
import { AnswerForm } from './AnswerForm';

const SHORT_TEXT: PublicExercise = {
  type: 'short_text',
  skill: 'geography.capitals',
  difficulty: 1,
  language: 'en',
  prompt: 'Capital of Switzerland?',
  values: {},
  options: [],
  unit: null,
  widget: null,
  hint_count: 0,
};

describe('AnswerForm', () => {
  beforeEach(async () => {
    await i18n.changeLanguage('en');
  });

  it('sends a typed short-text answer without the number hint', async () => {
    const onSubmit = vi.fn();
    render(<AnswerForm exercise={SHORT_TEXT} disabled={false} onSubmit={onSubmit} />);
    expect(screen.queryByText('You can type 0.75 or 3/4.')).not.toBeInTheDocument();
    await userEvent.type(screen.getByLabelText('Your answer'), ' Bern ');
    await userEvent.click(screen.getByRole('button', { name: 'Check' }));
    expect(onSubmit).toHaveBeenCalledWith('Bern');
  });
});
