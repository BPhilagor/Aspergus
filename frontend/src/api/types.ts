/**
 * Types mirroring the backend schemas (`backend/app/schemas`).
 * Keep them in sync with `docs/api.md`.
 */

/** Role of a user account. */
export type UserRole = 'teacher' | 'student';

/** Languages supported by the UI and the exercises. */
export const LANGUAGES = ['fr', 'de', 'it', 'en'] as const;

/** One of the supported languages. */
export type Language = (typeof LANGUAGES)[number];

/** Public view of a user (`UserOut`). */
export interface User {
  id: number;
  email: string;
  display_name: string;
  role: UserRole;
  language: Language;
}

/** Payload of `POST /api/auth/register`. */
export interface RegisterPayload {
  email: string;
  password: string;
  display_name: string;
  role: UserRole;
  language: Language;
}

/** Payload of `POST /api/auth/login`. */
export interface LoginPayload {
  email: string;
  password: string;
}

/** A class (`ClassOut`). The join code is only present for its teacher. */
export interface Classroom {
  id: number;
  name: string;
  teacher_id: number;
  join_code: string | null;
}

/** A student listed to the teacher of a class (`StudentOut`). */
export interface Student {
  id: number;
  display_name: string;
}

/** One field-level validation problem. */
export interface FieldError {
  loc: (string | number)[];
  message: string;
}

/** Consistent error body returned by the backend (`ErrorBody`). */
export interface ErrorBody {
  code: string;
  message: string;
  details: FieldError[];
}

/** Exercise types (`ExerciseType`). */
export type ExerciseType = 'numeric' | 'mcq' | 'short_text';

/** Exercise template as stored by the backend; see `docs/exercise-format.md`. */
export interface ExerciseTemplate {
  type: ExerciseType;
  skill: string;
  difficulty: number;
  language: Language;
  prompt: string;
  [field: string]: unknown;
}

/** An exercise session (`SessionOut`). */
export interface ExerciseSession {
  id: number;
  class_id: number;
  title: string;
  description: string;
  language: Language;
  published: boolean;
  exercise_count: number;
  /** Exercises answered by the viewing student; `null` for teachers (UI-06). */
  answered: number | null;
  /** Round the viewing student is in, starting at 1; `null` for teachers (SOLVE-07). */
  round_number: number | null;
  /** Best number of correct answers in a single round; `null` for teachers (SOLVE-07). */
  best_correct: number | null;
  /** Where the viewing student stands (D-58); `null` for teachers. */
  status: SessionStatus | null;
  /** Class session a review session was started from; `null` for a class session. */
  review_of: number | null;
}

/** Where a student stands in a session (`SessionStatus`, D-58). */
export type SessionStatus = 'not_done' | 'to_review' | 'done';

/** Payload of `POST /api/classes/{id}/sessions`. */
export interface SessionCreatePayload {
  title: string;
  description?: string;
  language: Language;
}

/** Payload of `PATCH /api/sessions/{id}`. */
export type SessionUpdatePayload = Partial<
  Pick<ExerciseSession, 'title' | 'description' | 'language' | 'published'>
>;

/** An exercise as seen by its teacher (`ExerciseOut`). */
export interface Exercise {
  id: number;
  session_id: number;
  position: number;
  origin: 'teacher' | 'llm';
  validated: boolean;
  template: ExerciseTemplate;
}

/** Closed catalog of interactive widgets (`WidgetKind`, FMT-06). */
export type WidgetKind = 'fraction_bars' | 'number_line' | 'function_graph';

/** A widget and the template variables it binds (`Widget`). */
export interface Widget {
  kind: WidgetKind;
  bind: string[];
}

/** An MCQ option shown to students (`PublicOption`). */
export interface PublicOption {
  id: string;
  text: string;
}

/** A concrete exercise without its solution (`PublicExercise`). */
export interface PublicExercise {
  type: ExerciseType;
  skill: string;
  difficulty: number;
  language: Language;
  prompt: string;
  values: Record<string, number>;
  options: PublicOption[];
  unit: string | null;
  widget: Widget | null;
  hint_count: number;
}

/** Sample instance shown to the teacher (`ExercisePreview`). */
export interface ExercisePreview {
  exercise: PublicExercise;
  hints: string[];
  explanation: string;
  expected: string;
}

/** Response of `POST /api/sessions/{id}/next` (`NextExerciseOut`). */
export interface NextExercise {
  done: boolean;
  total: number;
  /** Answered in the current round only. */
  answered: number;
  correct: number;
  /** Scores of the earlier rounds of this session, oldest first (SOLVE-07). */
  previous_rounds: RoundScore[];
  attempt_id: number | null;
  position: number | null;
  hints_used: number;
  revealed_hints: string[];
  exercise: PublicExercise | null;
}

/** Score of an earlier round of a session (`RoundScore`). */
export interface RoundScore {
  number: number;
  answered: number;
  correct: number;
}

/** Feedback after an answer (`AnswerResult`). */
export interface AnswerResult {
  correct: boolean;
  expected: string;
  explanation: string;
  misconception: string | null;
}

/** A revealed hint (`HintOut`). */
export interface Hint {
  hint: string;
  hints_used: number;
  remaining: number;
}

/** One exercise of the current round, in the student's overview (`ExerciseStatus`). */
export interface ExerciseStatus {
  position: number;
  answered: boolean;
  correct: boolean | null;
  attempt_id: number | null;
  /** Prompt of an answered exercise, so it can be re-read; `null` before answering. */
  prompt: string | null;
  answer: string | null;
  expected: string | null;
  explanation: string | null;
  hints_used: number;
}

/** Response of `GET /api/sessions/{id}/overview` (`SessionOverviewOut`). */
export interface SessionOverview {
  total: number;
  answered: number;
  correct: number;
  round_number: number;
  previous_rounds: RoundScore[];
  items: ExerciseStatus[];
}

/** Accepted document formats. */
export type DocumentKind = 'pdf' | 'md' | 'txt';

/** A teacher document (`DocumentOut`). */
export interface CourseDocument {
  id: number;
  session_id: number;
  title: string;
  filename: string;
  kind: DocumentKind;
  size_bytes: number;
  created_at: string;
  chunk_count: number;
}

/** A course excerpt cited by the assistant or a reminder (`CitationOut`). */
export interface Citation {
  citation: string;
  document_id: number;
  document_title: string;
  index: number;
  text: string;
}

/** A sanitized message as sent to the model (`ChatMessage`). */
export interface SentMessage {
  role: 'system' | 'user' | 'assistant';
  content: string;
}

/** Kind of a shared form field (`FieldKind`), which decides how a filled value is checked. */
export type FieldKind =
  'text' | 'textarea' | 'number' | 'select' | 'multiselect' | 'boolean' | 'number_map';

/** Value of a shared form field. */
export type FieldValue = string | number | boolean | string[] | Record<string, number>;

/** A field of a shared form, as described to the assistant (`FormFieldSpec`). */
export interface FormFieldSpec {
  name: string;
  kind: FieldKind;
  description?: string;
  options?: string[];
  minimum?: number;
  maximum?: number;
  value?: FieldValue;
}

/** A form the user and the assistant both fill (`SharedFormSpec`, AST-04). */
export interface SharedFormSpec {
  id: string;
  title: string;
  route: string;
  mounted: boolean;
  /** The assistant may submit it when the user asks (D-64). */
  submittable: boolean;
  fields: FormFieldSpec[];
}

/** The page the user writes from (`PageIn`). */
export interface AssistantPage {
  path: string;
  attempt_id: number | null;
}

/** Payload of `POST /api/assistant/stream` (`AssistantRequest`). */
export interface AssistantRequest {
  message: string;
  page: AssistantPage;
  forms: SharedFormSpec[];
}

/** Opens a page of the application (`NavigateAction`). */
export interface NavigateAction {
  type: 'navigate';
  path: string;
}

/** Puts checked values in a shared form (`FillFormAction`). */
export interface FillFormAction {
  type: 'fill_form';
  form: string;
  values: Record<string, FieldValue>;
  /** Submit the form right away (only for submittable forms, D-64). */
  submit?: boolean;
}

/** An action the assistant runs in the browser. */
export type AssistantAction = NavigateAction | FillFormAction;

/** Read-only tool used by the assistant's planner (`ToolName`). */
export type AssistantTool = 'read_page' | 'search_course';

/** The planner is using a tool (`AssistantStatus`). */
export interface AssistantStatus {
  tool: AssistantTool;
  target: string;
}

/** A message of the assistant conversation (`AssistantMessageOut`). */
export interface AssistantMessage {
  id: number;
  role: 'user' | 'assistant';
  content: string;
  page_path: string;
  citations: string[];
  actions: AssistantAction[];
  model: string | null;
  created_at: string;
}

/** The assistant's stored reply (`AssistantReply`). */
export interface AssistantReply {
  message: AssistantMessage;
  sources: Citation[];
  sent_to_model: SentMessage[];
}

/** Payload of `POST /api/sessions/{id}/generate` (`GenerationRequest`). */
export interface GenerationPayload {
  objectives: string;
  skills: string[];
  count: number;
  difficulty: number;
  types: ExerciseType[];
  language: Language;
  use_documents: boolean;
}

/** A generated template refused by the verifier (`RejectedExercise`). */
export interface RejectedExercise {
  index: number;
  skill: string | null;
  prompt: string | null;
  issues: FieldError[];
}

/** Result of a generation run (`GenerationOut`). */
export interface GenerationResult {
  id: number;
  model: string;
  prompt_version: string;
  exercises: Exercise[];
  rejected: RejectedExercise[];
  repaired: number;
  sources: Citation[];
  sent_to_model: SentMessage[];
}

/** Mastery bands (`MasteryLevel`). */
export type MasteryLevel = 'weak' | 'developing' | 'mastered';

/** Results on one skill (`SkillStat`); rates and mastery are between 0 and 1. */
export interface SkillStat {
  skill: string;
  attempts: number;
  correct: number;
  success_rate: number;
  mastery: number;
  level: MasteryLevel;
  /** Attempts needed to validate the skill; missing ones count as 0 (D-59). */
  required: number;
  /** Scores (0–1) of the last `required` attempts, oldest first; empty at class level. */
  history: number[];
}

/** Per-skill results of one student (`StudentStats`). */
export interface StudentStats {
  student_id: number;
  display_name: string;
  answered: number;
  skills: SkillStat[];
}

/** A misconception of wrong MCQ answers (`MisconceptionStat`). */
export interface MisconceptionStat {
  misconception: string;
  skill: string;
  count: number;
  students: number;
}

/** A repeated wrong answer (`WrongAnswerStat`). */
export interface WrongAnswerStat {
  exercise_id: number;
  skill: string;
  prompt: string;
  answer: string;
  count: number;
}

/** Dashboard data of a class (`ClassStats`). */
export interface ClassStats {
  class_id: number;
  /** Session the numbers come from; `null` when nothing was answered yet. */
  session_id: number | null;
  answered: number;
  skills: SkillStat[];
  students: StudentStats[];
  weak_skills: string[];
  misconceptions: MisconceptionStat[];
  wrong_answers: WrongAnswerStat[];
}

/** Kind of a progress stage (`StageKind`): a round of the session or a review. */
export type StageKind = 'round' | 'review';

/** One step of a student's progress in a session (`ProgressStage`). */
export interface ProgressStage {
  kind: StageKind;
  /** Starting at 1 within its kind; round 1 is the first pass over every skill. */
  number: number;
}

/** Mastery of one skill at the end of each stage (`SkillEvolution`). */
export interface SkillEvolution {
  skill: string;
  /** Values between 0 and 1, aligned with the stages; `null` before the first attempt. */
  mastery: (number | null)[];
}

/** Response of `GET /api/sessions/{id}/progress` (`SessionProgressOut`). */
export interface SessionProgress {
  session_id: number;
  status: SessionStatus;
  answered: number;
  skills: SkillStat[];
  stages: ProgressStage[];
  evolution: SkillEvolution[];
}

/** A skill of a session with the attempts needed to validate it (`SkillTargetOut`). */
export interface SkillTarget {
  skill: string;
  /** Validated exercises of the skill in the session. */
  exercise_count: number;
  required: number;
  /** Value used when the teacher sets none. */
  default_required: number;
}

/** Summary of class gaps by the diagnosis agent (`DiagnosisOut`). */
export interface Diagnosis {
  summary: string;
  model: string;
  prompt_version: string;
  sent_to_model: SentMessage[];
}

/** Practice session planned by Apertus from the class results (`PracticePlanOut`, STAT-05). */
export interface PracticePlan {
  title: string;
  objectives: string;
  skills: string[];
  difficulty: number;
  rationale: string;
  session_id: number;
  language: Language;
  source_session_id: number | null;
  model: string;
  prompt_version: string;
  sent_to_model: SentMessage[];
}

/** A review of weak skills (`RemediationOut`). */
export interface Remediation {
  id: number;
  class_id: number;
  session_id: number;
  /** Class session the review was started from. */
  source_session_id: number;
  skills: string[];
  reminder: string | null;
  sources: Citation[];
  model: string | null;
  exercise_count: number;
  created_at: string;
  sent_to_model: SentMessage[];
}

/** Kinds of AI output a teacher can rate (`FeedbackKind`). */
export type FeedbackKind = 'exercise' | 'tutor_reply';

/** Thumbs up or down (`Rating`). */
export type Rating = 'up' | 'down';

/** Payload of `PUT /api/feedback` (`FeedbackRequest`). */
export interface FeedbackPayload {
  kind: FeedbackKind;
  target_id: number;
  rating: Rating;
  comment: string;
}

/** A stored rating (`FeedbackOut`). */
export interface Feedback {
  id: number;
  kind: FeedbackKind;
  target_id: number;
  rating: Rating;
  comment: string;
  updated_at: string;
}

/** A tutor reply shown to the teacher for review (`TutorReplyReview`). */
export interface TutorReplyReview {
  message_id: number;
  student_name: string;
  exercise_prompt: string;
  question: string;
  reply: string;
  citations: string[];
  model: string | null;
  created_at: string;
}

/** Step of a running generation (`GenerationStage`). */
export type GenerationStage = 'writing' | 'verifying' | 'repairing' | 'saving';

/** Progress event of `POST /sessions/{id}/generate/stream` (`GenerationProgress`). */
export interface GenerationProgress {
  stage: GenerationStage;
  /** Text pieces received from the model so far, about one token each. */
  tokens: number;
}

/** Translation status of a course for the current user (TRL-01, D-66). */
export interface TranslationStatus {
  source_language: Language;
  target_language: Language;
  /** The user reads this course in another language than it was written in. */
  needed: boolean;
  /** Texts not translated yet; the first opening translates them. */
  missing: number;
  /** Texts the model could not translate this time; they stay in the original. */
  failed: number;
}

/** One chunk of a course document, as the student reads it. */
export interface DocumentChunkText {
  index: number;
  citation: string;
  text: string;
  translated: boolean;
}

/** A course document as text, translated when the student reads another language. */
export interface DocumentText extends TranslationStatus {
  document_id: number;
  title: string;
  chunks: DocumentChunkText[];
}
