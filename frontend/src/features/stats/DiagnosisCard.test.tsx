import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as statsApi from '../../api/stats';
import i18n from '../../i18n';
import { DiagnosisCard } from './DiagnosisCard';

vi.mock('../../api/stats');

describe('DiagnosisCard', () => {
  beforeEach(async () => {
    vi.resetAllMocks();
    await i18n.changeLanguage('en');
  });

  it('shows the summary with its model and payload on demand', async () => {
    vi.mocked(statsApi.diagnoseClass).mockResolvedValue({
      summary: 'Léa confuses denominators.',
      model: 'swiss-ai/apertus-v1.5-70b',
      prompt_version: 'diagnosis_system@1',
      sent_to_model: [{ role: 'user', content: 'Student_2: fractions.comparison' }],
    });
    render(
      <MemoryRouter>
        <DiagnosisCard classId={4} sessionId={7} />
      </MemoryRouter>,
    );
    await userEvent.setup().click(screen.getByRole('button', { name: 'Analyse the class' }));
    expect(statsApi.diagnoseClass).toHaveBeenCalledWith(4, 7);
    expect(await screen.findByText('Léa confuses denominators.')).toBeInTheDocument();
    expect(screen.getByText(/apertus-v1.5-70b/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Analyse again' })).toBeEnabled();
  });
});
