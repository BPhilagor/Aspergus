import { LANGUAGES, type FormFieldSpec, type SharedFormSpec, type UserRole } from '../../api/types';
import { MAX_DIFFICULTY, MAX_GENERATED_EXERCISES, MIN_DIFFICULTY } from '../generation/constants';
import { MAX_REQUIRED_ATTEMPTS, MIN_REQUIRED_ATTEMPTS } from '../sessions/skillTargets';

/** Identifiers of the forms the user and the assistant both fill (AST-04). */
export const SHARED_FORM_IDS = {
  createClass: 'create_class',
  joinClass: 'join_class',
  createSession: 'create_session',
  generateExercises: 'generate_exercises',
  skillTargets: 'skill_targets',
  reviewGaps: 'review_gaps',
} as const;

/** Identifier of a shared form. */
export type SharedFormId = (typeof SHARED_FORM_IDS)[keyof typeof SHARED_FORM_IDS];

/** Static description of a shared form; texts are written for the model, in English. */
export interface SharedFormDefinition {
  id: SharedFormId;
  title: string;
  /** Page holding the form, in the backend's `{id}` notation (`site_map.ROUTE_TEMPLATES`). */
  route: string;
  roles: readonly UserRole[];
  /** The assistant may submit the form when the user asks (D-64); the user submits the others. */
  submittable?: boolean;
  /** Fields without values; dynamic options are added when the form is on the page. */
  fields: FormFieldSpec[];
}

const EXERCISE_TYPES = ['numeric', 'mcq'];

/** Every shared form of the application. */
export const FORM_CATALOG: readonly SharedFormDefinition[] = [
  {
    id: SHARED_FORM_IDS.createClass,
    title: 'Create a class',
    route: '/classes',
    roles: ['teacher'],
    fields: [{ name: 'name', kind: 'text', description: 'Class name, for example "6P Blue"' }],
  },
  {
    id: SHARED_FORM_IDS.joinClass,
    title: 'Join a class with the code given by the teacher',
    route: '/classes',
    roles: ['student'],
    fields: [{ name: 'join_code', kind: 'text', description: '6-character join code' }],
  },
  {
    id: SHARED_FORM_IDS.createSession,
    title: 'Create an exercise session in the class',
    route: '/classes/{id}',
    roles: ['teacher'],
    fields: [
      { name: 'title', kind: 'text', description: 'Session title' },
      {
        name: 'language',
        kind: 'select',
        description: 'Language of the session',
        options: [...LANGUAGES],
      },
    ],
  },
  {
    id: SHARED_FORM_IDS.generateExercises,
    title: 'Generate exercises with Apertus, verified by code before the teacher reviews them',
    route: '/sessions/{id}/edit',
    roles: ['teacher'],
    fields: [
      { name: 'objectives', kind: 'textarea', description: 'Learning objectives, in sentences' },
      {
        name: 'skills',
        kind: 'text',
        description: 'Skill tags separated by commas, such as fractions.addition',
      },
      {
        name: 'count',
        kind: 'number',
        description: 'Number of exercises',
        minimum: 1,
        maximum: MAX_GENERATED_EXERCISES,
      },
      {
        name: 'difficulty',
        kind: 'number',
        description: 'Difficulty',
        minimum: MIN_DIFFICULTY,
        maximum: MAX_DIFFICULTY,
      },
      {
        name: 'types',
        kind: 'multiselect',
        description: 'Exercise types',
        options: EXERCISE_TYPES,
      },
      { name: 'language', kind: 'select', description: 'Language', options: [...LANGUAGES] },
      { name: 'use_documents', kind: 'boolean', description: 'Use the course documents' },
    ],
  },
  {
    id: SHARED_FORM_IDS.skillTargets,
    title: 'Number of exercises a student must solve to validate each skill of the session',
    route: '/sessions/{id}/edit',
    roles: ['teacher'],
    fields: [
      {
        name: 'required',
        kind: 'number_map',
        description: 'Required attempts per skill tag',
        minimum: MIN_REQUIRED_ATTEMPTS,
        maximum: MAX_REQUIRED_ATTEMPTS,
      },
    ],
  },
  {
    id: SHARED_FORM_IDS.reviewGaps,
    title: 'Review my gaps: choose the skills, not mastered yet, to practise again',
    route: '/sessions/{id}',
    roles: ['student'],
    submittable: true,
    fields: [{ name: 'skills', kind: 'multiselect', description: 'Skills to review' }],
  },
];

/**
 * Describes the shared forms of a role for the assistant: forms on the page carry
 * their current fields and values, the others their static description.
 *
 * @param role - Role of the current user.
 * @param mounted - Current fields of the forms on the page, by form id.
 * @returns The forms to send with a message.
 */
export function describeForms(
  role: UserRole,
  mounted: ReadonlyMap<string, FormFieldSpec[]>,
): SharedFormSpec[] {
  return FORM_CATALOG.filter((form) => form.roles.includes(role)).map((form) => {
    const fields = mounted.get(form.id);
    return {
      id: form.id,
      title: form.title,
      route: form.route,
      mounted: fields !== undefined,
      submittable: form.submittable ?? false,
      fields: fields ?? form.fields,
    };
  });
}

/**
 * Returns the static fields of a form, to describe it with its current values.
 *
 * @param id - Form identifier.
 * @returns The fields of the catalog.
 */
export function catalogFields(id: SharedFormId): FormFieldSpec[] {
  return FORM_CATALOG.find((form) => form.id === id)?.fields ?? [];
}
