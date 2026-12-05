import { describe, expect, it } from 'vitest';
import type { PracticePlan } from '../../api/types';
import { practicePlanState, readPracticePlan } from './practicePlanState';

const PLAN: PracticePlan = {
  title: 'Fractions',
  objectives: 'Compare fractions.',
  skills: ['fractions.comparison'],
  difficulty: 2,
  rationale: 'Weakest skill.',
  session_id: 9,
  language: 'fr',
  source_session_id: 1,
  model: 'swiss-ai/apertus-v1.5-70b',
  prompt_version: 'practice_plan@1',
  sent_to_model: [],
};

describe('readPracticePlan', () => {
  it('reads the plan of the shown session', () => {
    expect(readPracticePlan(practicePlanState(PLAN), 9)).toBe(PLAN);
  });

  it('ignores a plan of another session', () => {
    expect(readPracticePlan(practicePlanState(PLAN), 3)).toBeNull();
  });

  it('ignores missing or malformed state', () => {
    expect(readPracticePlan(null, 9)).toBeNull();
    expect(readPracticePlan({ practicePlan: 'x' }, 9)).toBeNull();
  });
});
