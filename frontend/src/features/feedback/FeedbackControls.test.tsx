import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as feedbackApi from '../../api/feedback';
import i18n from '../../i18n';
import { FeedbackControls } from './FeedbackControls';

vi.mock('../../api/feedback');

describe('FeedbackControls', () => {
  beforeEach(async () => {
    vi.resetAllMocks();
    await i18n.changeLanguage('en');
  });

  it('saves a rating at once, then a comment with the same rating', async () => {
    vi.mocked(feedbackApi.saveFeedback).mockResolvedValue({
      id: 1,
      kind: 'tutor_reply',
      target_id: 5,
      rating: 'down',
      comment: '',
      updated_at: '2026-12-04T12:00:00Z',
    });
    const user = userEvent.setup();
    render(<FeedbackControls kind="tutor_reply" targetId={5} />);
    await user.click(screen.getByRole('button', { name: 'Not good' }));
    expect(feedbackApi.saveFeedback).toHaveBeenLastCalledWith({
      kind: 'tutor_reply',
      target_id: 5,
      rating: 'down',
      comment: '',
    });
    expect(await screen.findByRole('button', { name: 'Not good' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    await user.type(screen.getByRole('textbox'), 'Gives the answer away');
    await user.click(screen.getByRole('button', { name: 'Save the comment' }));
    expect(feedbackApi.saveFeedback).toHaveBeenLastCalledWith({
      kind: 'tutor_reply',
      target_id: 5,
      rating: 'down',
      comment: 'Gives the answer away',
    });
  });

  it('starts from a previous rating', () => {
    render(
      <FeedbackControls
        kind="exercise"
        targetId={3}
        initial={{
          id: 1,
          kind: 'exercise',
          target_id: 3,
          rating: 'up',
          comment: 'Nice',
          updated_at: '2026-12-04T12:00:00Z',
        }}
      />,
    );
    expect(screen.getByRole('button', { name: 'Good' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('textbox')).toHaveValue('Nice');
  });
});
