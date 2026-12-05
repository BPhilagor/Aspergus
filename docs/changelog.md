# Changelog

Notable changes, newest first.

## 2026-12-05: Project README
- **README (D-69):** full presentation for the submission: idea, features, added value of
  public AI, how to run and use it, architecture and agents, limits and next steps.

## 2026-12-05: Practice session from the class results
- **Practice plan (STAT-05, D-68):** the AI summary card on the dashboard has a "Create a
  practice session" button. Apertus plans a session from the results shown (skills,
  objectives, difficulty, rationale); a draft session opens with the plan explained and the
  generator filled in, ready to generate.
- **API:** `POST /classes/{id}/practice-sessions?session_id=`; prompt `practice_plan@1`.

## 2026-12-05: Diagnosis follows the selected session
- **Fix (STAT-03, D-67):** the AI summary on the class dashboard always analysed the whole
  history, whatever session was selected. It now analyses the session shown on the
  dashboard (`POST /classes/{id}/diagnosis?session_id=`), and a summary is cleared when the
  teacher picks another session.
- **Diagnosis prompt v2:** the model now gets participation (how many students answered and
  who has not started), how many students each class figure covers, and every answering
  student's results per skill. Before, one student out of 21 with full marks read as "the
  class masters the skill"; the summary now leads with participation. It also explains that
  mastery above the success rate means early mistakes corrected, not hesitation.

## 2026-12-05: Tidier session editor
- **Session editor (UI-03):** "Generate with Apertus" and "Add exercises" now share one card
  with two tabs (keyboard arrows supported; a half-filled form survives a tab switch, and the
  generator tab opens when the assistant fills it). The card and the course documents sit on
  the left, the exercise list on the right.
- **File pickers:** the document upload and the JSON import use a visible "Browse files…"
  button instead of the browser's plain input; the chosen file name is shown next to it.

## 2026-12-05: Course translation by Apertus
- **Translated courses (TRL-01, D-66):** a student whose language differs from the course's
  reads the session title, exercises and documents in their language. The first opening
  translates with Apertus and stores the result; a notice explains the wait; later openings
  and review copies are instant. Documents open in a new text reader, with the original file
  one click away.
- **API:** `GET/POST /sessions/{id}/translation`, `GET /documents/{id}/text`,
  `POST /documents/{id}/translation`; new table `translation`.
- **Config:** `LLM_MODEL_TRANSLATION` (default Apertus 70B).
- **Fix: language switch:** the switcher only changed the UI in the browser, so the old
  language came back after a reload and the model kept answering in it. It now stores the
  language in the account (`PATCH /api/me`), reverts when that fails, and an open session or
  document reloads (and is translated if needed) in the new language.
- **Fix:** the `models/` ignore rule also ignored `backend/app/models/`, so
  `models/assistant.py` was missing from the repository; the rule now only matches the root.

## 2026-12-05: Consistent teacher heatmap
- **Fix (D-65):** the teacher's mastery heatmap of a session now counts the answers of the
  students' reviews of that session, so it shows the same mastery as the student's own
  progress; a review answered last makes its session the default dashboard scope.

## 2026-12-05: Assistant navigation and formatting
- **"Lance ma révision" works (D-64):** the assistant submits "review my gaps" with the
  skills not mastered, or reopens the unfinished review instead of creating another one.
  Every student session in the page data lists `skills_to_review` and
  `open_review_player_path`; code guards keep the actions consistent.
- **The reply no longer says it cannot act:** the actions done are restated after the
  user's message, in the reply language.
- **"Launch the session" works (AST-04):** the class page data gives students the player of
  each session, the planner opens it for "start", "launch", "practise", "üben"..., and reads the
  class page first when the session is not on the current page.
- **Reply after an action:** the reply sees the page the user was taken to, gets the actions
  in words and no longer tells the user to click a link already followed.
- **Language:** the reply follows the language of the message (detected by code), else the
  preferred language.
- **Formatting:** assistant replies, reminders and tutor replies reviewed by teachers render
  **bold**, *italic*, `code`, lists and headings (safe Markdown subset, D-63).

## 2026-12-05: Global Apertus assistant
- **Assistant everywhere (AST-01):** a button in the corner of every page opens one
  conversation with Apertus, kept across pages, with "New conversation".
- **Reads and acts (AST-02..05):** it sees the data of the current page, can read other pages
  and search the course (shown while it works), opens pages and **prefills shared forms**:
  create or join a class, create a session, generate exercises, attempts required per skill,
  review my gaps. Filled fields are marked; the user corrects them and submits (D-61).
- **Tutor (AST-06):** on the player, the same assistant follows the tutor rules (no answer,
  solution never sent while pending, redaction); the tutor box is replaced by a "Need help?"
  card that opens it.
- **API:** `GET /api/assistant/messages`, `POST /api/assistant/conversations`,
  `POST /api/assistant/stream` (`status`, `actions`, `delta`, `done` events). Removed:
  `/api/attempts/{id}/tutor`, `/tutor/stream`.
- **Config:** `LLM_MODEL_AGENT` (planner, default Apertus 70B).
- **Schema:** `assistantconversation` and `assistantmessage` replace `tutormessage`.

## 2026-12-05: Required attempts per skill, evolution per stage
- **Session editor (SES-07):** a "Skills of the session" table lists every skill with its
  number of exercises and the attempts needed to validate it, editable (1–30).
- **Mastery (D-59):** sum of the last `required` scores ÷ `required`, so missing attempts count
  as 0; the default is the number of exercises of the skill in the session (5 outside a
  session). The heatmap header shows the value per skill.
- **History bars:** the last `required` attempts instead of the last 12, followed by grey bars
  for the attempts not done yet, so few answers no longer look like wrong ones.
- **Student chart (STAT-04):** one point per stage: the session (first pass), each later round
  and each review, with labels in the axis, tooltip and table.
- **API:** `GET|PUT /api/sessions/{id}/skills`; `SkillStat.required`;
  `SessionProgress.stages`, evolution values per stage (`null` before the first attempt).
- **Schema:** new table `sessionskill` (created at startup, no reset needed).

## 2026-12-05: Student pages organised by session
- **Class page (UI-06):** students see only the sessions of the class, each with a status
  badge (not done, to review, done) and filters with counts; "Open" leads to a new session
  page. Teachers keep the session list, "New session" and the student list.
- **Session page (UI-08):** start or continue, "My progress" (mastery per skill) and a
  **mastery evolution chart** (one line per skill, mastery after each attempt, hover or
  arrow-key tooltip, table view), "Review my gaps" with **checkboxes** for the skills not
  mastered (greyed out when everything is mastered), earlier reviews and the session's
  course documents (D-58).
- **Documents (DOC-01, UI-04):** documents belong to a session and are uploaded from the
  session editor; the tutor, the generator and the reminder only use that session's
  documents (a review uses its source session's).
- **Reviews (REM-01):** started from a session with the chosen skills; their attempts count in
  that session's progress and status.
- **API:** `POST|GET /api/sessions/{id}/documents` replace the class routes;
  `GET /api/sessions/{id}/progress` replaces `GET /api/classes/{id}/stats/me`;
  `POST /api/sessions/{id}/remediation` (`{skills}`) and `GET /api/sessions/{id}/remediations`
  replace the class routes; new error `skill_not_reviewable`; `Session` gains `status` and
  `review_of`, `Document` has `session_id` instead of `class_id`, `Remediation` gains
  `source_session_id`.
- **Schema change:** `document.session_id`, `remediation.source_session_id`. No migration
  (D-23): reset the database and re-run the demo seed.
- **Fixes:** the teacher dashboard no longer reads `session_id` of missing data while
  loading; a type error in the player hook.

## 2026-12-04: Rounds made visible, statistics per session
- **Sessions (SOLVE-05, SOLVE-07, UI-06):** the class list shows the round number and the
  best score of a round; "Restart" is available **during** a round behind a confirmation
  instead of only on the results screen; one word for a round everywhere (`manche`,
  `Durchgang`, `round`) instead of mixing "trial" and "attempt".
- **Player:** `GET /api/sessions/{id}/overview` lists every exercise of the current round;
  answered ones open a read-only panel with the prompt, the answer given, the expected
  answer and the explanation (D-55).
- **Statistics (STAT-01, STAT-04, UI-02, UI-08):** both dashboards are scoped to one
  session, by default the one answered most recently, with a session selector; the
  response carries the `session_id` used. The diagnosis and the remediation keep the full
  history, so mastery stays comparable across lessons (D-56). The heatmap legend and the
  mastery note now describe the actual scope.
- **Review sessions (D-57):** the student's selector now lists their own gap-review sessions
  (they are private, so the class list never shows them), and "Ma progression" says which
  session the numbers come from. The teacher's default scope ignores those private sessions
  instead of silently reporting one student's review.
- **Session list:** newest session first, for teachers and students; the statistics selector
  no longer overflows its panel (long session titles are truncated).
- **API:** `Session` gains `round_number` and `best_correct`; `ClassStats` gains
  `session_id`; `GET /api/classes/{id}/stats/me` returns `MyStatsOut`; both statistics
  endpoints accept `?session_id=` (`404` for a session of another class).

## 2026-12-04: Restart sessions
- **SOLVE-07:** students can restart any session, including review sessions, whatever their
  score: "Restart the session" on the results screen, which also lists the earlier rounds'
  scores. `POST /api/sessions/{id}/restart`; new `sessionround` table, created automatically
  (D-54, replaces D-29). Every round counts in the mastery and its history.
- Restarting a round without any answer does nothing, rounds without answers are not listed,
  and students no longer see published sessions that have no validated exercise left (the
  player explains it instead of showing an empty, restartable session).
- **Review errors:** "Review my gaps" now explains why it cannot start (`nothing_to_review`,
  `no_practice_exercise`) instead of a generic "some fields are invalid".
- **Fix:** two simultaneous "next exercise" requests (for example a double render) created
  two pending attempts for the same exercise; only one is kept now.
- The heatmap legend explains that mastery is the mean of the last 5 attempts on the skill,
  across all sessions (one session's score can differ from it).

## 2026-12-04: Fixes after testing with a real model
- **Generated exercises (GEN-02):** the verifier rejects templates whose answer depends on
  values the student never sees (numbers written in the text while the solution uses random
  parameters), and the format reference tells the model so (D-51). The preview explains that
  values are drawn at random; "Draw again" only shows for parametric exercises.
- **Generation progress:** `POST /api/sessions/{id}/generate/stream` sends `progress` events
  (stage, tokens received); the form shows the current step, tokens and elapsed time (D-52).
  Diagnosis and review show the same activity bar with elapsed time.
- **Privacy:** pseudonyms copied by the model during repair are turned back into names, and the
  dataset export now pseudonymizes exercise outputs and teacher corrections (D-53).
- **Heatmap (STAT-01):** each cell shows the student's recent attempts as small bars (correct,
  with hints, wrong) next to the mastery; `SkillStat.history` in the API. Students see their
  own history in "My progress".
- **Tutor:** the chat follows new text unless the student scrolled up; "What was sent to the
  model" moved above the conversation, away from the send button.
- **My progress:** long skill names wrap instead of overflowing.

## 2026-12-04: First run with a real model
- Tested tutor (plain and streamed), diagnosis and generator end to end against a local
  `llama-server` (see `setup.md`, *Local model*). No code change was needed to use it.
- **Fix (FMT-07):** texts with an expression in braces (`{a + c}`) are rejected; they were
  shown as is. Braces without variables (`{1, 2, 3}`) stay allowed.
- **Generator prompt v2:** a numeric answer is one number and a typed fraction is read as its
  value, so a fraction answer uses the fraction's value, never a numerator alone.

## 2026-12-04: Short-text exercises
- **FMT-02:** new `short_text` type: the teacher lists accepted answers (with placeholders,
  optional case sensitivity); answers are normalized and checked by code (D-50). Form,
  player text field and labels in four languages.
- The generator refuses `short_text` in `types` (its format reference does not cover it).

## 2026-12-04: Model benchmark
- **APX-02:** `python -m app.bench.run --model A --model B` scores models on the generator
  (verifier pass rate at the first try) and the tutor (solution leaks, reply language,
  Socratic question, length, latency) and prints a Markdown table (D-49).
- **I18N-03 (exploratory):** the benchmark asks the tutor a question in Romansh.
- Tutor message builders are now public (`build_tutor_messages`, `context_message`).

## 2026-12-04: Streamed tutor replies
- **TUT-05:** `POST /api/attempts/{id}/tutor/stream` sends the reply as server-sent events;
  the player shows it as it is written. Redaction and name restoration are exact on every
  piece (D-48). Model errors arrive as an `error` event.
- **LLM client:** `LLMClient.stream` (retries before the first token, cache shared with
  `complete`, logs time to first token); the HTTP transport parses OpenAI-style SSE.

## 2026-12-04: Exercise form
- **SES-02:** "Add exercises" opens on a form (type, skill, difficulty, question, answer with
  tolerance and unit or choices with the correct one and misconceptions, hints, explanation)
  that builds a fixed template; the JSON editor and import stay available for random values.

## 2026-12-04: Interactive widgets
- **Widgets (FMT-06, SOLVE-06, SES-06):** fraction bars following the typed answer, a number
  line the student clicks or drives with arrow keys to answer, and a polynomial graph marking
  the answer; drawn in the player and in the teacher preview (D-47).
- **Validation:** each widget kind checks how many variables it binds.
- **Privacy fix:** students only receive the values bound to the widget, not every drawn or
  derived value (a derived value could be the answer).
- Demo exercises and the generator's format reference use widgets.

## 2026-12-04: Student progress and exercise editing
- **UI-06:** sessions show the student's progress (`answered` in `Session`) with
  Start / Continue / See my results.
- **Exercise editing:** "Edit" on every exercise opens its JSON; saving validates it, and for a
  generated exercise the edit becomes the dataset correction (FB-02).
- Statuses updated after an audit: i18n (no hard-coded UI text), accessibility, reduced
  motion, privacy and transparency views, model badges.

## 2026-12-04: Teacher feedback and open dataset
- **Feedback (FB-01, 02):** teachers rate generated exercises and tutor replies (👍/👎 and a
  comment or correction); each rating stores a pseudonymized snapshot with model and prompt
  version. Generated templates are kept unedited (`generatedtemplate`), so edits become
  corrections (D-46).
- **Dataset (FB-03):** `GET /api/classes/{id}/feedback/export` downloads anonymized JSONL.
- **UI:** rating controls on generated exercises; "Tutor answers to review" with export on
  the dashboard. New tables are created automatically.

## 2026-12-04: Demo seed
- **Demo data (DEMO-01):** `python -m app.demo.seed` creates a French fractions class: teacher,
  20 students (FR/DE/IT/EN preferences), course document, published session of 6 exercises
  and 111 simulated answers with clear gaps (adding fractions with different denominators)
  and misconceptions (D-45). See `setup.md`.

## 2026-12-04: Remediation
- **Remediation (REM-01..03):** "Review my gaps" picks the student's weakest skills, writes a
  theory reminder grounded in course excerpts (with citations) and creates a private practice
  session from validated class exercises; its attempts update mastery (D-44).
- **API:** `POST /api/classes/{id}/remediation`, `GET /api/classes/{id}/remediations`,
  `GET /api/remediations/{id}`; new `remediation` table (created automatically).
- **UI:** review page (reminder, sources, practice link) and "Review my gaps" with previous
  reviews in the student's progress panel.
- **Refactor:** citation helpers shared in `services/citations.py`; `skill_words` in retrieval.

## 2026-12-04: Statistics and teacher dashboard
- **Statistics (STAT-01, 02, 04):** `GET /api/classes/{id}/stats` (teacher) returns class and
  per-student mastery per skill, weak skills, frequent misconceptions and repeated wrong
  answers; `GET /api/classes/{id}/stats/me` returns a student's own mastery (D-41, D-42).
- **Diagnosis agent (STAT-03):** `POST /api/classes/{id}/diagnosis` turns the statistics
  into a short summary of gaps, likely causes and a teaching suggestion, in the teacher's
  language; names pseudonymized and restored.
- **UI:** class dashboard page (AI summary, heatmap, skill bars, gaps, frequent mistakes)
  linked from the class page; "My progress" panel for students; shared "What was sent to
  the model" view.

## 2026-12-04: Exercise generator and verifier
- **Generator (GEN-01, 03, 05):** `POST /api/sessions/{id}/generate` asks Apertus (generation
  model) for exercise templates from the teacher's objectives, skill tags, count, difficulty,
  types and language, grounded in up to 5 course excerpts; structured output with retries.
- **Verifier (GEN-02):** every template is checked by code (schema, 20 sample draws, language
  and type, typable answers, answer not in the prompt, distinct options, no duplicates);
  rejected ones get one repair round with their issues.
- **Review (GEN-04):** generated exercises are stored unvalidated, linked to a new
  `generationrun` table; `POST /api/exercises/{id}/approve` makes them visible to students.
- **UI:** "Generate with Apertus" form in the session editor with a report of created, repaired
  and rejected exercises, sources and the sanitized payload; "Apertus" badge and "Approve"
  button on generated exercises.
- **Breaking (database):** new column `exercise.generation_id`; delete an older SQLite
  database to recreate the schema (D-23).
- Docs: decisions D-37..D-40.

## 2026-12-04: LLM layer, documents and tutor
- **LLM client:** single wrapper with mandatory pseudonymization, retries with backoff,
  model ID and latency logs, demo file cache (`LLM_CACHE_MODE`), HTTP 503 on failure;
  structured outputs validated with at most two retries; versioned prompt files.
- **Privacy (PRIV-01, 02, 04):** students become `Student_<id>`, the teacher `Teacher`;
  emails and phone numbers are removed; names are restored only in the UI.
- **Documents (DOC-01..05):** upload PDF, Markdown or text (type checked against content,
  size-limited, random storage names), text extraction, chunking, listing, inline download.
- **Tutor (TUT-01..03, 06):** Socratic chat next to each exercise, BM25Plus retrieval with
  citations, reply in the student's language, solution never sent while pending and redacted
  from replies; UI shows sources, the model ID and what was sent to the model.
- Docs: new `llm.md`; decisions D-32..D-36.

## 2026-12-04: Exercise sessions and solving
- **Sessions (SES-01, 03, 05):** create, edit, publish and unpublish sessions in a class; add
  exercises from a JSON editor or a `.json` import (all or nothing, errors located by index);
  preview a random instance with its solution; delete exercises.
- **Solving (SOLVE-01..05):** students start or resume published sessions, get one exercise at
  a time with on-demand hints, answers checked server-side, animated feedback with the
  explanation, an animated progress bar and a final score. Every attempt is stored
  (seed, values, answer, correctness, misconception, hints, timing).
- **Frontend:** class page (sessions, students), session editor (UI-03) and exercise
  player (UI-07); FR/DE/IT/EN translations.
- Decisions D-28..D-31.

## 2026-12-04: M0 foundations and first core features
- **Backend** (`backend/`, uv, Python 3.13): FastAPI app under `/api`, settings from
  environment, SQLite through SQLModel, consistent error bodies, `/health`.
- **Auth (AUTH-01..05):** register, login, logout, `/me`; argon2 hashes; database-backed
  sessions with an HttpOnly, SameSite=Lax cookie; teacher and student roles.
- **Classes (CLS-01..04):** create with a unique join code, join, list classes and students,
  visibility checks.
- **Exercise format v1 (FMT-01, 03, 04, 05, 07):** `numeric` and `mcq` templates, parameters,
  derived values, constraints, safe expressions (simpleeval), field-level validation, dry run,
  instantiation and answer checking (`docs/exercise-format.md`).
- **Frontend** (`frontend/`): React + Vite + TypeScript strict + Tailwind + Motion, typed API
  client, i18n FR/DE/IT/EN, login/register (UI-01) and classes pages; ESLint, Prettier, Vitest.
- **Docker:** `backend` and `frontend` (nginx) images, `compose.yaml` with the `app-data`
  volume and healthchecks, `.env.example`.
- **Docs:** `setup.md`, `api.md`, `data-model.md`, `exercise-format.md`; decisions D-22..D-27.

## 2026-12-04: Project setup
- Added the agent coding rules (`agents/INSTRUCTIONS.md`) and the static project brief (`agents/CONTEXT.md`), loaded through `CLAUDE.md`.
- Added the project documentation and tracking: specification, progress tracker, decision log, architecture, documentation index.
- Dev container: added `uv`, the Docker CLI and compose (no daemon), and published dev ports 8000/5173 on localhost.
- Added `.gitignore`; removed `opencode.json`.
