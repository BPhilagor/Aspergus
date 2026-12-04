# Backend API

All routes are prefixed with **`/api`**. In production nginx proxies `/api/` to
the backend; in development Vite does. `GET /health` also exists without the
prefix, for container healthchecks. FastAPI serves an OpenAPI explorer at `/docs`.

## Conventions

- **Authentication:** an HttpOnly, `SameSite=Lax` session cookie (`SESSION_COOKIE_NAME`,
  default `lp_session`), set by register and login. `Secure` follows
  `SESSION_COOKIE_SECURE`. The server stores only a SHA-256 hash of the token.
- **Errors** always use the same body:

  ```json
  { "code": "invalid_credentials", "message": "Invalid email or password", "details": [] }
  ```

  `details` lists field problems as `{ "loc": [...], "message": "..." }`.

| HTTP | `code` values |
|---|---|
| 401 | `not_authenticated`, `invalid_credentials` |
| 403 | `forbidden` (wrong role) |
| 404 | `not_found`, `invalid_join_code` |
| 409 | `email_taken`, `already_member` |
| 422 | `validation_error`, `invalid_template`, `nothing_to_review`, `no_practice_exercise` (review requests) |
| 503 | `llm_unavailable`, `llm_invalid_output` (model unreachable or unusable output) |

## Endpoints

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| GET | `/health` | none | | `{status: "ok"}` |
| POST | `/auth/register` | none | `{email, password (8–128), display_name, role: teacher\|student, language?: fr\|de\|it\|en}` | `201 User` and session cookie |
| POST | `/auth/login` | none | `{email, password}` | `User` and session cookie |
| POST | `/auth/logout` | optional | | `204`, session revoked and cookie cleared |
| GET | `/me` | user | | `User` |
| POST | `/classes` | teacher | `{name}` | `201 Class` with `join_code` |
| GET | `/classes` | user | | `Class[]`: owned (teacher) or joined (student) |
| POST | `/classes/join` | student | `{join_code}` (6 chars, case-insensitive) | `Class` |
| GET | `/classes/{id}` | owner or member | | `Class` (`404` if not visible) |
| GET | `/classes/{id}/students` | owner teacher | | `Student[]`, sorted by name |
| POST | `/classes/{id}/sessions` | owner teacher | `{title, description?, language}` | `201 Session` (unpublished) |
| GET | `/classes/{id}/sessions` | owner or member | | `Session[]`, newest first: all for the teacher; for students, published ones with at least one validated exercise |
| GET | `/sessions/{id}` | owner, or member if published | | `Session` |
| PATCH | `/sessions/{id}` | owner teacher | `{title?, description?, language?, published?}` | `Session`; publishing needs ≥ 1 validated exercise (`422`) |
| GET | `/sessions/{id}/exercises` | owner teacher | | `Exercise[]` in order |
| POST | `/sessions/{id}/exercises` | owner teacher | `{templates: object[]}` (1–50, see `exercise-format.md`) | `201 Exercise[]`; all or nothing, errors located as `["templates", i, ...]` |
| PUT | `/exercises/{id}` | owner teacher | `{template}` | `Exercise`; marks it validated and drops unanswered attempts |
| POST | `/exercises/{id}/approve` | owner teacher | | `Exercise`, now validated, template unchanged (GEN-04) |
| DELETE | `/exercises/{id}` | owner teacher | | `204` |
| GET | `/exercises/{id}/preview` | owner teacher | | `ExercisePreview`: a fresh random instance with its solution |
| POST | `/sessions/{id}/next` | member student, published | | `NextExercise`: resumes the pending attempt or serves the next unanswered exercise |
| GET | `/sessions/{id}/overview` | member student, published | | `SessionOverview`: every exercise of the current round, with the answer and the correction of answered ones (SOLVE-05) |
| POST | `/sessions/{id}/restart` | member student, published | | `NextExercise` of a new round, from the first exercise (SOLVE-07); does nothing if the current round has no answer |
| POST | `/attempts/{id}/hint` | attempt owner | | `Hint`; `409` when no hint is left |
| POST | `/attempts/{id}/answer` | attempt owner | `{answer}` (number or option id, ≤ 100 chars) | `AnswerResult`; `409` if already answered, `422` if not a number |
| POST | `/classes/{id}/documents` | owner teacher | multipart: `file` (PDF, `.md`, `.txt`, ≤ `MAX_UPLOAD_BYTES`), `title?` | `201 Document`; type checked against content, text extracted and chunked |
| GET | `/classes/{id}/documents` | owner or member | | `Document[]` |
| GET | `/documents/{id}/file` | owner or member | | The original file, inline, `X-Content-Type-Options: nosniff` |
| GET | `/documents/{id}/chunks` | owner or member | | `Chunk[]` with their citation labels |
| DELETE | `/documents/{id}` | owner teacher | | `204`, file removed |
| GET | `/classes/{id}/stats` | owner teacher | `session_id?` (else the session answered most recently) | `ClassStats` (STAT-01, 02); `404` when that session is not in the class |
| POST | `/classes/{id}/diagnosis` | owner teacher | | `Diagnosis`; `422` if the class has no answers (no model call), `503` if the model fails (STAT-03) |
| GET | `/classes/{id}/stats/me` | member student | `session_id?` (else the session they answered last) | `MyStatsOut`: own mastery per skill plus the session it is scoped to (STAT-04) |
| POST | `/classes/{id}/remediation` | member student | | `201 Remediation` with `sent_to_model`; `422 nothing_to_review` if every skill is mastered, `422 no_practice_exercise` if no validated class exercise practises the weak skills (REM-01, 02) |
| GET | `/classes/{id}/remediations` | member student | | `Remediation[]`, own reviews, newest first |
| GET | `/remediations/{id}` | owning student | | `Remediation` (`sent_to_model` empty) |
| PUT | `/feedback` | teacher of the output's class | `{kind: "exercise" \| "tutor_reply", target_id, rating: "up" \| "down", comment?}` | `Feedback`; replaces a previous rating; `422` for teacher-written exercises (FB-01, 02) |
| GET | `/classes/{id}/feedback` | owner teacher | | `Feedback[]`, own ratings |
| GET | `/classes/{id}/tutor-replies` | owner teacher | | `TutorReplyReview[]`, 20 newest |
| GET | `/classes/{id}/feedback/export` | owner teacher | | `application/x-ndjson` attachment, one anonymized record per rating (FB-03) |
| GET | `/attempts/{id}/tutor` | attempt owner | | `TutorMessage[]` |
| POST | `/attempts/{id}/tutor` | attempt owner | `{question}` (≤ 1000 chars) | `TutorReply`; see `llm.md` |
| POST | `/attempts/{id}/tutor/stream` | attempt owner | `{question}` | `text/event-stream`: `delta` events `{text}`, then `done` with `TutorReply`, or `error` with the error body (TUT-05). Access errors are normal HTTP errors |
| POST | `/sessions/{id}/generate` | owner teacher | `GenerationRequest` (`types` only `numeric` and `mcq`) | `201 GenerationOut`; `503 llm_unavailable` or `llm_invalid_output` when the model fails; see `llm.md` |
| POST | `/sessions/{id}/generate/stream` | owner teacher | `GenerationRequest` | `text/event-stream`: `progress` events `GenerationProgress`, then `done` with `GenerationOut`, or `error` with the error body. Access errors are normal HTTP errors |

## Schemas

```ts
User    = { id, email, display_name, role: "teacher" | "student", language: "fr" | "de" | "it" | "en" }
Class   = { id, name, teacher_id, join_code: string | null }   // join_code only for the owner
Student = { id, display_name }
Session = { id, class_id, title, description, language, published, exercise_count, answered,
            round_number, best_correct }
          // exercise_count counts only validated exercises for students;
          // answered = exercises the viewing student answered in their current round,
          // round_number = which round they are in (1-based), best_correct = their best
          // number of correct answers in a single round (null for teachers, UI-06, SOLVE-07)
Exercise = { id, session_id, position, origin: "teacher" | "llm", validated, template }
PublicExercise = { type, skill, difficulty, language, prompt, values, options: {id, text}[],
                   unit, widget, hint_count }   // no solution, no correctness, no misconceptions
ExercisePreview = { exercise: PublicExercise, hints: string[], explanation, expected }
NextExercise = { done, total, answered, correct,               // current round only
                 previous_rounds: { number, answered, correct }[], // earlier rounds with answers
                 attempt_id, position, hints_used, revealed_hints: string[],
                 exercise: PublicExercise | null }
AnswerResult = { correct, expected, explanation, misconception }
Hint = { hint, hints_used, remaining }
SessionOverview = { total, answered, correct, round_number,
                    previous_rounds: { number, answered, correct }[],
                    items: { position, answered, correct, attempt_id, prompt, answer, expected,
                             explanation, hints_used }[] }
                    // prompt/answer/expected/explanation stay null until the exercise is answered
Document = { id, class_id, title, filename, kind: "pdf" | "md" | "txt", size_bytes, created_at, chunk_count }
Chunk = { id, document_id, index, text, citation }          // citation: "doc:<document_id>#<index>"
TutorMessage = { id, role: "student" | "tutor", content, citations: string[], model, created_at }
TutorReply = { message: TutorMessage, sources: Citation[], sent_to_model: {role, content}[] }
Citation = { citation, document_id, document_title, index, text }
SkillStat = { skill, attempts, correct, success_rate, mastery, level: "weak" | "developing" | "mastered",
              history: number[] }   // scores of the last 12 attempts, oldest first; [] at class level
StudentStats = { student_id, display_name, answered, skills: SkillStat[] }
MyStatsOut = StudentStats & { session_id: number | null }   // the session the numbers come from
ClassStats = { class_id, session_id, answered, skills: SkillStat[],      // class level, mastery = mean of students
               students: StudentStats[],                    // every member, even without answers
               weak_skills: string[],                       // ≤ 3 not mastered, weakest first
               misconceptions: { misconception, skill, count, students }[],   // top 5
               wrong_answers: { exercise_id, skill, prompt, answer, count }[] } // top 5, given ≥ 2 times
Remediation = { id, class_id, session_id, skills: string[], reminder: string | null,
                sources: Citation[], model, exercise_count, created_at, sent_to_model }
                // reminder is null when the model was unavailable; practice still works
Feedback = { id, kind, target_id, rating, comment, updated_at }
TutorReplyReview = { message_id, student_name, exercise_prompt, question, reply, citations,
                     model, created_at }
Diagnosis = { summary, model, prompt_version, sent_to_model: {role, content}[] }  // names restored in summary
GenerationRequest = { objectives (1–1000 chars), skills?: string[] (≤ 5 dotted tags),
                      count?: 1–10 (default 5), difficulty?: 1–5 (default 2),
                      types?: ("numeric" | "mcq")[] (default both),
                      language?: "fr" | "de" | "it" | "en" (default: session language),
                      use_documents?: bool (default true) }
GenerationProgress = { stage: "writing" | "verifying" | "repairing" | "saving",
                       tokens }   // text pieces received from the model, about one token each
GenerationOut = { id, model, prompt_version, exercises: Exercise[],   // origin "llm", validated false
                  rejected: { index, skill, prompt, issues: {loc, message}[] }[],
                  repaired, sources: Citation[], sent_to_model: {role, content}[] }
```

### Solving flow

1. `POST /sessions/{id}/next` creates an **attempt** with a random seed and returns the
   instance. Calling it again returns the same attempt until it is answered (resume).
2. `POST /attempts/{id}/hint` reveals hints one by one; they are counted (SOLVE-04).
3. `POST /attempts/{id}/answer` checks the answer server-side and stores it. Each
   exercise is answered once per round; then `next` moves on, and returns
   `done: true` with the score at the end.
4. `POST /sessions/{id}/restart` starts a new round (D-54). Earlier rounds keep their
   scores (`previous_rounds`) and their attempts still count in the statistics. Two
   concurrent `next` calls keep a single pending attempt. The player offers the restart
   at any point in the round, after a confirmation (D-55).
5. `GET /sessions/{id}/overview` lists the exercises of the current round in order with
   their status; answered ones carry the prompt, the answer, the expected answer and the
   explanation, so a student can re-read them without solving them again (D-55).

Emails are stored lower-cased. A class that exists but is not visible to the
caller returns `404`, so its existence is not leaked (CLS-04).

### Mastery (`services/stats.py`)

- Dashboards (teacher and student) are **scoped to one session**: by default the session
  containing the most recent answered attempt, or the `session_id` requested (D-56). The
  scope selects the attempts everything is computed from; `session_id` in the response says
  which session was used (`null` when nothing was answered).
- The teacher's default scope ignores the students' **private remediation sessions** (D-44,
  D-57), which their session list never shows; a student's default scope includes their own
  review session, and the UI selector lists them (D-57).
- Diagnosis and remediation pass the **`all` scope**: they analyse the full history, so the
  mastery window stays comparable across lessons.
- Only **answered** attempts inside the scope count.
- Attempt score: `0` if wrong; if correct, `1 − 0.15 × hints used`, at least `0.5`.
- **Mastery** of a student on a skill = mean score of their **last 5** attempts on it, so it
  rises after remediation (REM-03). **Success rate** = correct / all attempts.
- Bands: `weak` below 0.5, `developing` below 0.8, `mastered` from 0.8.

### Remediation sessions

A review creates a regular, published `ExerciseSession` that only its student can see:
`GET /classes/{id}/sessions` never lists it, and other students get `404`. Its attempts are
normal attempts, so they count in the statistics (REM-03).
