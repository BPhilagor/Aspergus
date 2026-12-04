import { describe, expect, it } from 'vitest';
import { buildTemplate, draftErrors, emptyDraft } from './simpleTemplate';

describe('simple exercise form', () => {
  it('builds a fixed numeric template', () => {
    const draft = {
      ...emptyDraft(),
      skill: 'Fractions.Addition',
      prompt: ' 1/4 + 2/4 = ? ',
      answer: '3/4',
      tolerance: '0,01',
      unit: '',
      hints: 'Add the numerators.\n\n Keep the denominator. ',
      explanation: '1 + 2 = 3',
    };
    expect(draftErrors(draft)).toEqual([]);
    expect(buildTemplate(draft, 'fr')).toEqual({
      type: 'numeric',
      skill: 'fractions.addition',
      difficulty: 2,
      language: 'fr',
      prompt: '1/4 + 2/4 = ?',
      hints: ['Add the numerators.', 'Keep the denominator.'],
      explanation: '1 + 2 = 3',
      solution: { expr: '0.75', tolerance: 0.01 },
    });
  });

  it('builds an MCQ with one correct choice and misconceptions on wrong ones', () => {
    const draft = {
      ...emptyDraft(),
      type: 'mcq' as const,
      options: [
        { text: '2/8', misconception: 'Adds_Denominators' },
        { text: '1/2', misconception: 'ignored' },
      ],
      correctIndex: 1,
    };
    const template = buildTemplate(draft, 'en');
    expect(template.options).toEqual([
      { id: 'a', text: '2/8', correct: false, misconception: 'adds_denominators' },
      { id: 'b', text: '1/2', correct: true },
    ]);
  });

  it('reports answers that are not numbers and empty choices', () => {
    expect(draftErrors({ ...emptyDraft(), answer: 'three', tolerance: 'x' })).toEqual([
      'answer_not_number',
      'tolerance_not_number',
    ]);
    expect(draftErrors({ ...emptyDraft(), type: 'mcq' })).toEqual(['empty_option']);
  });
});

describe('simple short-text exercise', () => {
  it('builds accepted answers from lines and requires one', () => {
    const draft = { ...emptyDraft(), type: 'short_text' as const, accepted: 'Berne\n\n Bern ' };
    expect(draftErrors(draft)).toEqual([]);
    expect(buildTemplate(draft, 'fr')).toMatchObject({
      type: 'short_text',
      accepted: ['Berne', 'Bern'],
      case_sensitive: false,
    });
    expect(draftErrors({ ...draft, accepted: ' \n' })).toEqual(['no_accepted']);
  });
});
