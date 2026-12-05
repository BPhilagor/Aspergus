import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as generationApi from '../../api/generation';
import i18n from '../../i18n';
import { WithAssistant } from '../../test/WithAssistant';
import { GeneratorForm } from './GeneratorForm';

vi.mock('../../api/generation');

const RESULT = {
  id: 1,
  model: 'swiss-ai/apertus-v1.5-70b',
  prompt_version: 'generator_system@1',
  exercises: [],
  rejected: [
    {
      index: 1,
      skill: 'fractions.addition',
      prompt: 'Rechne 1/2 + 1/4',
      issues: [{ loc: ['language'], message: "Must be 'fr'" }],
    },
  ],
  repaired: 1,
  sources: [
    { citation: 'doc:2#0', document_id: 2, document_title: 'Fractions', index: 0, text: 'x' },
  ],
  sent_to_model: [{ role: 'user' as const, content: 'Student_7 struggles' }],
};

describe('GeneratorForm', () => {
  beforeEach(async () => {
    vi.resetAllMocks();
    await i18n.changeLanguage('en');
  });

  it('sends the request and reports rejected templates and sources', async () => {
    vi.mocked(generationApi.generateExercises).mockResolvedValue(RESULT);
    const onGenerated = vi.fn().mockResolvedValue(undefined);
    render(<GeneratorForm sessionId={3} language="fr" onGenerated={onGenerated} />, {
      wrapper: WithAssistant,
    });
    const user = userEvent.setup();
    await user.type(screen.getByLabelText('Learning objectives'), 'Add fractions');
    await user.type(screen.getByLabelText('Skill tags (optional)'), 'Fractions.Addition, geo.area');
    await user.click(screen.getByLabelText('Multiple choice'));
    await user.click(screen.getByRole('button', { name: 'Generate' }));

    expect(generationApi.generateExercises).toHaveBeenCalledWith(
      3,
      {
        objectives: 'Add fractions',
        skills: ['fractions.addition', 'geo.area'],
        count: 5,
        difficulty: 2,
        types: ['numeric'],
        language: 'fr',
        use_documents: true,
      },
      expect.any(Function),
    );
    expect(onGenerated).toHaveBeenCalled();
    expect(await screen.findByText('1 exercise rejected by the verifier:')).toBeInTheDocument();
    expect(screen.getByText('language')).toBeInTheDocument();
    expect(screen.getByText(/Fractions \[doc:2#0\]/)).toBeInTheDocument();
  });

  it('shows the current step and the tokens received while the model works', async () => {
    vi.mocked(generationApi.generateExercises).mockImplementation(
      (_session, _payload, onProgress) => {
        onProgress({ stage: 'verifying', tokens: 120 });
        return new Promise(() => undefined);
      },
    );
    render(<GeneratorForm sessionId={3} language="fr" onGenerated={vi.fn()} />, {
      wrapper: WithAssistant,
    });
    const user = userEvent.setup();
    await user.type(screen.getByLabelText('Learning objectives'), 'Add fractions');
    await user.click(screen.getByRole('button', { name: 'Generate' }));
    expect(await screen.findByRole('status')).toHaveTextContent(
      'Our code is checking each exercise…',
    );
    expect(screen.getByText(/120 tokens received/)).toBeInTheDocument();
  });

  it('cannot be sent without objectives or types', async () => {
    render(<GeneratorForm sessionId={3} language="fr" onGenerated={vi.fn()} />, {
      wrapper: WithAssistant,
    });
    const user = userEvent.setup();
    expect(screen.getByRole('button', { name: 'Generate' })).toBeDisabled();
    await user.type(screen.getByLabelText('Learning objectives'), 'Add fractions');
    await user.click(screen.getByLabelText('Numeric'));
    await user.click(screen.getByLabelText('Multiple choice'));
    expect(screen.getByRole('button', { name: 'Generate' })).toBeDisabled();
  });

  it('shows a translated error when the model is unavailable', async () => {
    vi.mocked(generationApi.generateExercises).mockRejectedValue(
      new ApiError(503, { code: 'llm_unavailable', message: 'down', details: [] }),
    );
    render(<GeneratorForm sessionId={3} language="fr" onGenerated={vi.fn()} />, {
      wrapper: WithAssistant,
    });
    const user = userEvent.setup();
    await user.type(screen.getByLabelText('Learning objectives'), 'Add fractions');
    await user.click(screen.getByRole('button', { name: 'Generate' }));
    expect(await screen.findByRole('alert')).toBeInTheDocument();
  });

  it('starts from the values planned by Apertus', () => {
    render(
      <GeneratorForm
        sessionId={3}
        language="fr"
        onGenerated={vi.fn()}
        prefill={{
          objectives: 'Compare fractions.',
          skills: ['fractions.comparison', 'fractions.addition'],
          difficulty: 3,
        }}
      />,
      { wrapper: WithAssistant },
    );
    expect(screen.getByLabelText('Learning objectives')).toHaveValue('Compare fractions.');
    expect(screen.getByLabelText('Skill tags (optional)')).toHaveValue(
      'fractions.comparison, fractions.addition',
    );
    expect(screen.getByLabelText('Difficulty')).toHaveValue('3');
    expect(screen.getByRole('button', { name: 'Generate' })).toBeEnabled();
  });
});
