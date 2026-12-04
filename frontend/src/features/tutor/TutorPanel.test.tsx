import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as tutorApi from '../../api/tutor';
import i18n from '../../i18n';
import { TutorPanel } from './TutorPanel';

vi.mock('../../api/tutor');

describe('TutorPanel', () => {
  beforeEach(async () => {
    vi.resetAllMocks();
    vi.mocked(tutorApi.fetchTutorMessages).mockResolvedValue([]);
    await i18n.changeLanguage('en');
  });

  it('shows the reply, its cited source, the model and the sanitized payload', async () => {
    vi.mocked(tutorApi.streamTutor).mockImplementation((_attempt, _question, onDelta) => {
      onDelta('What is a common ');
      return Promise.resolve({
        message: {
          id: 2,
          role: 'tutor',
          content: 'What is a common denominator? [doc:4#1]',
          citations: ['doc:4#1'],
          model: 'swiss-ai/apertus-v1.5-8b',
          created_at: '2026-12-04T12:00:00Z',
        },
        sources: [
          {
            citation: 'doc:4#1',
            document_id: 4,
            document_title: 'Fractions',
            index: 1,
            text: 'Excerpt',
          },
        ],
        sent_to_model: [{ role: 'user', content: 'I am Student_7' }],
      });
    });
    render(<TutorPanel attemptId={9} />);

    await userEvent.type(screen.getByLabelText('Your question'), 'I am Lea, help');
    await userEvent.click(screen.getByRole('button', { name: 'Send' }));

    expect(tutorApi.streamTutor).toHaveBeenCalledWith(9, 'I am Lea, help', expect.any(Function));
    expect(await screen.findByText('What is a common denominator?')).toBeInTheDocument();
    expect(screen.getByText(/Source: Fractions, excerpt 2/)).toBeInTheDocument();
    expect(screen.getByText('swiss-ai/apertus-v1.5-8b')).toBeInTheDocument();
    expect(screen.getByText(/I am Student_7/)).toBeInTheDocument();
  });

  it('explains when the model is unavailable', async () => {
    vi.mocked(tutorApi.streamTutor).mockRejectedValue(
      new ApiError(503, { code: 'llm_unavailable', message: '', details: [] }),
    );
    render(<TutorPanel attemptId={9} />);
    await userEvent.type(screen.getByLabelText('Your question'), 'help');
    await userEvent.click(screen.getByRole('button', { name: 'Send' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('The tutor is unavailable');
  });
});
