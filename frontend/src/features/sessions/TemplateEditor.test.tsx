import { fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import i18n from '../../i18n';
import { TemplateEditor } from './TemplateEditor';

describe('TemplateEditor', () => {
  beforeEach(async () => {
    await i18n.changeLanguage('en');
  });

  it('sends the pre-filled example template', async () => {
    const onAdd = vi.fn(() => Promise.resolve());
    render(<TemplateEditor language="fr" onAdd={onAdd} />);
    await userEvent.click(screen.getByRole('button', { name: /JSON/ }));
    await userEvent.click(screen.getByRole('button', { name: 'Add' }));
    expect(onAdd).toHaveBeenCalledWith([
      expect.objectContaining({ type: 'numeric', language: 'fr' }),
    ]);
  });

  it('reports invalid JSON without calling the backend', async () => {
    const onAdd = vi.fn(() => Promise.resolve());
    render(<TemplateEditor language="fr" onAdd={onAdd} />);
    await userEvent.click(screen.getByRole('button', { name: /JSON/ }));
    fireEvent.change(screen.getByRole('textbox'), { target: { value: '{oops' } });
    await userEvent.click(screen.getByRole('button', { name: 'Add' }));
    expect(screen.getByRole('alert')).toHaveTextContent('This is not valid JSON.');
    expect(onAdd).not.toHaveBeenCalled();
  });

  it('adds a fixed exercise from the form', async () => {
    const onAdd = vi.fn(() => Promise.resolve());
    const user = userEvent.setup();
    render(<TemplateEditor language="en" onAdd={onAdd} />);
    await user.type(screen.getByLabelText('Skill'), 'fractions.addition');
    await user.type(screen.getByLabelText('Question'), 'What is 1/4 + 2/4?');
    await user.type(screen.getByLabelText('Correct answer'), '3/4');
    await user.type(screen.getByLabelText('Explanation shown after the answer'), 'Add numerators.');
    await user.click(screen.getByRole('button', { name: 'Add' }));
    expect(onAdd).toHaveBeenCalledWith([
      expect.objectContaining({ type: 'numeric', solution: { expr: '0.75', tolerance: 0 } }),
    ]);
  });

  it('explains a non-numeric answer before sending', async () => {
    const onAdd = vi.fn(() => Promise.resolve());
    const user = userEvent.setup();
    render(<TemplateEditor language="en" onAdd={onAdd} />);
    await user.type(screen.getByLabelText('Skill'), 'a.b');
    await user.type(screen.getByLabelText('Question'), 'Q');
    await user.type(screen.getByLabelText('Correct answer'), 'three');
    await user.type(screen.getByLabelText('Explanation shown after the answer'), 'E');
    await user.click(screen.getByRole('button', { name: 'Add' }));
    expect(screen.getByRole('alert')).toHaveTextContent('must be a number');
    expect(onAdd).not.toHaveBeenCalled();
  });
});
