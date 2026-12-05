import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import i18n from '../../i18n';
import { stubAssistant } from '../../test/stubAssistant';
import { WithAssistant } from '../../test/WithAssistant';
import { AssistantDock } from './AssistantDock';

function renderDock(state = stubAssistant()) {
  render(
    <WithAssistant state={state}>
      <MemoryRouter>
        <AssistantDock />
      </MemoryRouter>
    </WithAssistant>,
  );
  return state;
}

describe('AssistantDock', () => {
  beforeEach(async () => {
    await i18n.changeLanguage('en');
  });

  it('opens the panel from the corner button', async () => {
    const state = renderDock();
    await userEvent.setup().click(screen.getByRole('button', { name: /Apertus assistant/ }));
    expect(state.setOpen).toHaveBeenCalledWith(true);
  });

  it('sends a message and shows the tool in use', async () => {
    const send = vi.fn().mockResolvedValue(undefined);
    renderDock(
      stubAssistant({
        open: true,
        send,
        pending: true,
        status: { tool: 'search_course', target: 'fractions' },
      }),
    );
    expect(screen.getByText('Searching the course: “fractions”…')).toBeInTheDocument();
    const user = userEvent.setup();
    await user.type(screen.getByLabelText('Your message'), 'Help');
    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled();
  });

  it('lists the actions run by a reply', () => {
    renderDock(
      stubAssistant({
        open: true,
        messages: [
          {
            id: 1,
            role: 'assistant',
            content: 'Done: **bold** step.',
            page_path: '/classes',
            citations: [],
            actions: [
              { type: 'navigate', path: '/classes/2' },
              { type: 'fill_form', form: 'create_session', values: { title: 'T' } },
            ],
            model: 'swiss-ai/apertus-v1.5-8b',
            created_at: '2026-12-05T10:00:00Z',
          },
        ],
      }),
    );
    expect(screen.getByRole('link', { name: 'Opened page: /classes/2' })).toHaveAttribute(
      'href',
      '/classes/2',
    );
    expect(screen.getByText(/Prefilled form: Create a session/)).toBeInTheDocument();
    expect(screen.getByText('bold').tagName).toBe('STRONG');
  });

  it('sends the typed message when idle', async () => {
    const send = vi.fn().mockResolvedValue(undefined);
    renderDock(stubAssistant({ open: true, send }));
    const user = userEvent.setup();
    await user.type(screen.getByLabelText('Your message'), 'Open my class{Enter}');
    expect(send).toHaveBeenCalledWith('Open my class');
  });
});
