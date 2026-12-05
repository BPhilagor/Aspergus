import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import i18n from '../../i18n';
import { WithAssistant } from '../../test/WithAssistant';
import { ExerciseSourcesPanel } from './ExerciseSourcesPanel';
import { nextTab } from './sourceTabs';

vi.mock('../../api/generation');

function renderPanel() {
  render(
    <ExerciseSourcesPanel
      sessionId={3}
      language="fr"
      onGenerated={vi.fn().mockResolvedValue(undefined)}
      onAdd={vi.fn().mockResolvedValue(undefined)}
    />,
    { wrapper: WithAssistant },
  );
}

describe('nextTab', () => {
  it('moves right and wraps around', () => {
    expect(nextTab('generate', 1)).toBe('add');
    expect(nextTab('add', 1)).toBe('generate');
  });

  it('moves left and wraps around', () => {
    expect(nextTab('generate', -1)).toBe('add');
  });
});

describe('ExerciseSourcesPanel', () => {
  beforeEach(async () => {
    await i18n.changeLanguage('en');
  });

  it('shows the generator first', () => {
    renderPanel();
    expect(screen.getByRole('tab', { name: /Generate with Apertus/ })).toHaveAttribute(
      'aria-selected',
      'true',
    );
    expect(screen.getByRole('button', { name: 'Generate' })).toBeVisible();
  });

  it('switches to the add tab on click and keeps the generator mounted', async () => {
    renderPanel();
    const user = userEvent.setup();
    await user.type(screen.getByLabelText('Learning objectives'), 'Fractions');
    await user.click(screen.getByRole('tab', { name: 'Add exercises' }));

    expect(screen.getByRole('tab', { name: 'Add exercises' })).toHaveAttribute(
      'aria-selected',
      'true',
    );
    expect(screen.queryByRole('button', { name: 'Generate' })).not.toBeInTheDocument();

    await user.click(screen.getByRole('tab', { name: /Generate with Apertus/ }));
    expect(screen.getByLabelText('Learning objectives')).toHaveValue('Fractions');
  });

  it('moves between tabs with the arrow keys', async () => {
    renderPanel();
    const user = userEvent.setup();
    await user.click(screen.getByRole('tab', { name: /Generate with Apertus/ }));
    await user.keyboard('{ArrowRight}');

    const addTab = screen.getByRole('tab', { name: 'Add exercises' });
    expect(addTab).toHaveAttribute('aria-selected', 'true');
    expect(addTab).toHaveFocus();
  });
});
