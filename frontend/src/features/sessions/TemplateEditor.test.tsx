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
    await userEvent.click(screen.getByRole('button', { name: 'Add' }));
    expect(onAdd).toHaveBeenCalledWith([
      expect.objectContaining({ type: 'numeric', language: 'fr' }),
    ]);
  });

  it('reports invalid JSON without calling the backend', async () => {
    const onAdd = vi.fn(() => Promise.resolve());
    render(<TemplateEditor language="fr" onAdd={onAdd} />);
    fireEvent.change(screen.getByRole('textbox'), { target: { value: '{oops' } });
    await userEvent.click(screen.getByRole('button', { name: 'Add' }));
    expect(screen.getByRole('alert')).toHaveTextContent('This is not valid JSON.');
    expect(onAdd).not.toHaveBeenCalled();
  });
});
