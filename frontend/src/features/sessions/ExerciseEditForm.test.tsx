import { fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import i18n from '../../i18n';
import { ExerciseEditForm } from './ExerciseEditForm';

const TEMPLATE = {
  type: 'mcq' as const,
  skill: 'fractions.comparison',
  difficulty: 1,
  language: 'fr' as const,
  prompt: 'Quelle fraction ?',
};

describe('ExerciseEditForm', () => {
  beforeEach(async () => {
    await i18n.changeLanguage('en');
  });

  it('saves the edited template', async () => {
    const onSave = vi.fn().mockResolvedValue(undefined);
    render(<ExerciseEditForm template={TEMPLATE} onSave={onSave} onCancel={vi.fn()} />);
    const editor = screen.getByRole('textbox');
    fireEvent.change(editor, { target: { value: JSON.stringify({ ...TEMPLATE, difficulty: 2 }) } });
    await userEvent.setup().click(screen.getByRole('button', { name: 'Save' }));
    expect(onSave).toHaveBeenCalledWith({ ...TEMPLATE, difficulty: 2 });
  });

  it('reports invalid JSON without calling the server', async () => {
    const onSave = vi.fn();
    render(<ExerciseEditForm template={TEMPLATE} onSave={onSave} onCancel={vi.fn()} />);
    fireEvent.change(screen.getByRole('textbox'), { target: { value: '{ nope' } });
    await userEvent.setup().click(screen.getByRole('button', { name: 'Save' }));
    expect(screen.getByRole('alert')).toHaveTextContent('This is not valid JSON.');
    expect(onSave).not.toHaveBeenCalled();
  });
});
