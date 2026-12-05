# Progress Tracker

Read at the start of every session. At the end of every session, update
**Current State** and append an entry to **Session Log**. Requirement statuses
are tracked in [`specification.md`](specification.md).

---

## Current State

- **Phase:** every requirement that can be built without the API key is done. What is left
  needs the key, Docker on a host, or people (pitch, submission).
- **Done:** all P0 and P1 features, and FMT-02 (`short_text`, P2):
  - AUTH, CLS, FMT (with widgets and short text), SES, SOLVE, DOC, TUT (with streaming), PRIV,
    GEN, STAT, REM, FB, DEMO-01, APX-01/02, every UI page.
  - Exercise form, exercise editing, student progress per session.
  - Round overview in the player (re-read an answered exercise), restart during a round,
    round number and best score in the class list, session-scoped dashboards (D-55, D-56).
  - Student pages organised by session (D-58): class page with status filters, session page
    with progress, mastery evolution chart, skill choice for reviews and session documents.
  - Required attempts per skill set by the teacher, mastery over them, grey bars for missing
    attempts, evolution chart per stage (D-59, SES-07).
  - **Global assistant** on every page (AST-01..06, D-60..D-62): planner with read-only tools,
    page navigation and shared forms the user checks and submits; tutor rules on the player.
  - Benchmark script (`python -m app.bench.run`).
  - Practice session planned by Apertus from the dashboard (STAT-05, D-68).
- **Checks:**
  - Backend: 268 tests; ruff and `mypy --strict` are clean.
  - Frontend: 132 tests; ESLint, Prettier and `tsc` are clean.
  - `docker compose config -q` passes.
  - Non-LLM endpoints answer in < 6 ms at p95 (`architecture.md`).
  - Every LLM feature worked end to end against a local OpenAI-compatible model (llama.cpp,
    see `setup.md`); the assistant (planner + streamed reply) is tested against **Apertus**
    through the Public AI key (2026-12-05). Generation, diagnosis and reminder not yet.
- **In progress:** none.
- **Next steps:**
  1. **Human:** test the global assistant in the browser (not checked visually by the agent),
     and run `docker compose up --build` (NFR-01, M0).
  2. With the key:
     - ~~Check the request format and the streaming~~: done 2026-12-05, standard OpenAI SSE
       chunks, works end to end through the tutor.
     - Run `python -m app.bench.run` on Apertus 8b, 70b and a reference model (Q-04..Q-06).
     - Write the results and at least one weakness in `llm.md` (APX-03).
     - ~~Measure the tutor's time to first token (NFR-05)~~: 0.4–0.6 s with
       `apertus-v1.5-8b`, full reply ~6 s (2026-12-05, 2 questions).
     - Read the Romansh replies (I18N-03).
  3. Tune `generator_system` if the verifier pass rate is low; record the demo cache (DEMO-02).
  4. Pitch rehearsal and submission (M5, M6).
- **Blockers:** no Docker daemon (by design).
- **Schema:** `tutormessage` is gone (D-60); an existing database keeps the orphan table,
  harmless; the new `assistant*` tables are created at startup.
- **Notes:**
  - "Apertus Learning" is a placeholder name until Q-02 is settled.
  - In the agent container, use `npx -y npm@10 install` (npm 9 crashes, see `setup.md`).
  - Git identity in the container: `git config user.name "Benjamin Philagor"` and
    `git config user.email "benjamin.philagor@gmail.com"` (set once per container).
  - Local dev database: re-seeded with `python -m app.demo.seed` (demo class id 1).
  - **Public AI key available (2026-12-05):** it lives only in the git-ignored `.env`
    (`PUBLICAI_BASE_URL=https://api.publicai.co/v1`, Apertus `v1.5-70b` for generation and
    `v1.5-8b` for chat). The gateway documents a required `User-Agent` header; httpx sends
    its default one. Free plan: 100 requests/min per key, $2 starter credit; no embeddings
    endpoint (D-09 still holds). Unit tests always mock the client.
  - The dev servers run in the container on `0.0.0.0`: backend `8000`, Vite `5173`; the
    local OpenAI-compatible model is on `http://strata:8080/v1`, so `.env` keeps
    `FRONTEND_PORT=8081` for `docker compose` and the LLM overrides are passed as
    environment variables when starting uvicorn (`host` port 8080 is taken by the model).

---

## Open Questions

| ID | Question | Owner | Status |
|---|---|---|---|
| Q-01 | Team size and role split (plan assumes 4: backend, LLM, student UI, teacher UI and pitch) | Team | Open |
| Q-02 | Product name | Team | Open |
| Q-03 | Demo subject and school level (proposal: fractions, ~10–12 years old) | Team | Open |
| Q-04 | Does the Public AI API expose embeddings? What are the rate limits? | LLM owner | Open |
| Q-05 | 8b vs 70b latency and quality for chat | LLM owner | Open |
| Q-06 | Which other model is used for the Apertus comparison (APX-02)? | LLM owner | Open |

When a question is answered, set its status to `Answered`, and record the answer in
[`decisions.md`](decisions.md) if it is a decision.

---

## Session Log

> One entry per session, newest last. Keep it short: what changed, what was
> decided, what is next. Reference requirement IDs (e.g. `AUTH-01`) and
> decision IDs (e.g. `D-08`).

### Session 1: 2026-12-04
- Analysed the challenge (`subject.txt`, `slides.pdf`) and validated the idea's fit (D-01, D-02).
- Fixed the SELinux labelling issue on `/workspace` (host: `semanage fcontext` + `restorecon -F`; use `mv -Z` or `cp` to bring files in).
- Wrote `PLAN.md` (French brainstorm, historical), `agents/INSTRUCTIONS.md`,
  `agents/CONTEXT.md`, `CLAUDE.md`, `docs/specification.md`, `docs/decisions.md`,
  `docs/architecture.md` and this file.
- Dev container: added uv, the Docker CLI and compose, and published ports 8000/5173; filled `.gitignore`.
- Decided that `agents/` is static and all tracking lives in `docs/` (D-21).
- **Next:** M0 (see Current State).

### Session 2: 2026-12-04
- M0: scaffolded `backend/` (uv, FastAPI, SQLModel) and `frontend/` (Vite, React, TS strict,
  Tailwind, Motion, i18next), Docker images, `compose.yaml`, `.env.example`.
- Implemented AUTH-01..05, CLS-01..04, UI-01 and the exercise format v1 with its engine
  (FMT-01/03/04/05/07; FMT-02/06 partly).
- Decided D-22 (toolchain pinned to Node 20), D-23 (no migrations), D-24 (DB sessions),
  D-25 (`/api` prefix), D-26 (exercise format details), D-27 (404 for hidden classes).
- **Next:** see Current State. A human must confirm `docker compose up --build`.

### Session 3: 2026-12-04
- Committed the M0 work (`98ed77f`).
- Implemented sessions (SES-01/03/05; SES-02 as a JSON editor, D-31) and solving
  (SOLVE-01..05) with seeded attempts (D-28), one answer per exercise (D-29) and pending
  attempts dropped on edit (D-30).
- Frontend: class page, session editor and exercise player, with tests.
- **Next:** see Current State.

### Session 4: 2026-12-04
- Committed sessions and solving (`3d2e527`).
- Built the LLM layer: client wrapper, privacy layer, cache, retries, structured outputs,
  versioned prompts (D-34, D-36).
- Implemented documents with chunking and BM25Plus retrieval (D-32, D-35) and the Socratic
  tutor with solution redaction (D-33), backend and UI.
- **Next:** see Current State.

### Session 5: 2026-12-04
- Committed the LLM layer, documents and tutor (`5ed5a42`).
- Implemented the generator and verifier (GEN-01..05): structured batch, per-template code
  verification, one repair round, `generationrun` table, approval endpoint (D-37..D-40).
- Frontend: "Generate with Apertus" form with a report, approve button on generated exercises.
- Committed the generator (`63295c3`).
- Statistics and dashboard (STAT-01, 02, 04; UI-02): mastery per skill from recent attempts
  (D-41), computed on request (D-42); diagnosis agent on demand (STAT-03, D-43).
- Committed statistics and dashboard (`07787ec`).
- Remediation (REM-01..03, UI-08): reminder grounded in documents, private practice session
  from validated exercises (D-44); shared citation helpers.
- Committed remediation (`9d06650`).
- Demo seed (DEMO-01) in `app/demo/` (D-45).
- Committed the demo seed (`40d76f7`) and seeded the local dev database.
- Teacher feedback and JSONL dataset export (FB-01..03, UI-05, D-46).
- Committed feedback (`af26490`).
- Student progress per session (UI-06) and the exercise "Edit" button (`feccc3a`).
- Interactive widgets: fraction bars, number line and function graph (FMT-06, SOLVE-06,
  SES-06, D-47). Only widget-bound values are sent to students (`708a175`).
- Exercise form without JSON (SES-02, `bd591cc`).
- Streamed tutor replies over SSE with safe cut points (TUT-05, D-48, `cf65061`).
- Benchmark `app/bench/` with an exploratory Romansh case (APX-02, I18N-03, D-49, `5bd3adf`).
- Measured non-LLM latency (NFR-05, `5b6dcbb`).
- Short-text exercises checked against accepted answers (FMT-02, D-50, `30c7346`).
- **Next:** see Current State. No schema change to existing tables this session (new JSON
  fields only), so the local database stays valid.

### Session 6: 2026-12-04
- No API key: ran a local model with llama.cpp (Vulkan, AMD iGPU) and pointed `.env` to it;
  no code change was needed. Tutor ~5 s, diagnosis ~11 s, generation of 3 exercises ~2 min.
- Real output revealed generator failures the fake model never produced: expressions inside
  placeholder braces, fraction answers stored as a numerator, numbers written in the text while
  the solution used hidden random parameters, a pseudonym copied during repair. Fixed by the
  schema, the verifier, the format reference (prompt v2) and name restoration (D-51, D-53).
- Seen, not fixable by code: a "what is left" question with the eaten amount as solution (the
  teacher review, GEN-04, is the safeguard); the tutor replied in French to an English-speaking
  student (to check with Apertus, APX-03).
- After user testing: streamed generation progress (D-52) and an activity bar for every model
  wait, attempt history in the heatmap, tutor auto-scroll, "what was sent" moved, progress
  panel overflow fixed.
- Second round of user testing: mastery (60 %) looked inconsistent with one session's score
  (it is the mean of the last 5 attempts across sessions; legend clarified), and finished
  reviews could not be practised again. Added session restarts with rounds (SOLVE-07, D-54)
  and fixed duplicate pending attempts from concurrent "next" calls.
- A published session left without validated exercises let students "restart" it endlessly,
  creating empty rounds: restarts are now idempotent, empty rounds hidden, such sessions hidden
  from students.

### Session 7: 2026-12-04
- Fresh container: `uv sync`, `npx -y npm@10 install`, `.env` from the example, demo seed
  re-run, git identity configured (see Notes). All checks green again.
- Ran the app without Docker (no daemon): uvicorn on `8000` and Vite on `5173` inside the
  container, with the LLM pointed at the local model (`http://strata:8080/v1`) through
  environment variables, so `.env` stays ready for Public AI; `FRONTEND_PORT=8081` for a
  later `docker compose` because port 8080 belongs to the model server on the host.
- Session UX (D-55): round overview in the player (`GET /sessions/{id}/overview`, read-only
  review of answered exercises), restart offered during a round behind a confirmation,
  `round_number` and `best_correct` in the class list, and one word for a round in every
  language.
- Statistics (D-56): dashboards scoped to one session, defaulting to the session answered
  last, with a selector; `session_id` in the responses; diagnosis and remediation keep the
  `all` scope. Legend and mastery notes updated to the real scope.
- After review: the statistics selector now includes the student's own review sessions and
  the teacher's default scope ignores them (D-57); one MCQ test was flaky (random option
  shuffle) and is now seeded through the attempt.
- The dev backend runs **without** the local-model overrides: the agent makes no LLM call at
  all (see Notes), so tutor, generation and diagnosis stay untested until the API key.
- 15 backend and 4 frontend tests added; measured the new endpoint (`architecture.md`).
- **Next:** unchanged (API key, `docker compose up --build` on the host, benchmark on
  Apertus, pitch).

### Session 8: 2026-12-05
- Ran the stack without Docker for user testing; reset the database and re-seeded the demo.
- User request: organise the student side by session (D-58). The class page lists the
  sessions with a status (not done, to review, done) and filters; a new session page shows
  progress, a mastery evolution chart (hand-written SVG, validated categorical palette, table
  view), "Review my gaps" with a choice of skills (disabled when all are mastered) and the
  session's documents. Documents moved from the class to the session (upload in the editor);
  reviews keep their source session and count in its progress. D-57 superseded.
- Schema change (no migration, D-23): the dev database was reset and re-seeded.
- Fixed two `tsc` errors found on the way (dashboard read `data.session_id` while loading).
- Second feedback (D-59, SES-07): the teacher sets per skill how many exercises validate it
  (table in the session editor); mastery = sum of the last N scores ÷ N; history bars show N
  slots with grey ones for missing attempts; the student chart shows one point per stage
  (first pass, later rounds, reviews). "First review" in the request meant the first pass of
  the session; reviews keep targeting the skills not mastered.
- **Next:** user testing of the new pages; unchanged otherwise (API key, Docker on the host,
  benchmark, pitch).
- Public AI key received and set in `.env` (Apertus `v1.5-70b` generation, `v1.5-8b` chat).
  Tutor tested end to end against Apertus: streaming works (first token 0.4–0.6 s, reply
  ~6 s, 63 deltas), citation `doc:1#3` kept, Socratic reply in French (NFR-05 met).
- User request: one global assistant instead of a chat box per page, able to read and
  navigate the whole site and to fill forms shared with the user (D-60..D-62, AST-01..06).
  Backend: `services/assistant.py` (planner JSON with `read_page` and `search_course`, checked
  `navigate` / `fill_form` actions, streamed reply), `assistant_pages.py` (page data through
  the services), `assistant_actions.py`, `site_map.py`; the tutor became the exercise rules
  of the assistant; `tutormessage` and `/attempts/{id}/tutor*` removed; teacher review of
  tutor replies reads `assistantmessage`. Frontend: `AssistantProvider` + dock in the layout,
  `useSharedForm` on six forms (create/join class, create session, generator, required
  attempts, review my gaps), filled fields marked until edited.
- Tested against Apertus: teacher "prepare a session on percentages" fills the session
  form; "go to the fractions session and prepare 4 easy MCQs" opens the editor and fills the
  7 generator fields (6 s); a student insisting for the answer gets a Socratic step; "show
  my progress" opens the session page. Prompts are cached per process: restart (or touch a
  `.py` file with `--reload`) after editing a prompt.
- Feedback on the assistant: replies need Markdown, and "launch the exercise session" did not
  take the student there (the planner opened the session page; the class page data had no
  player link). Fixed (D-63): `player_path` per session for students, a planner rule for
  start/launch/practise intents (reading the class page first if needed), actions described in
  words and the new page's data given to the reply, reply language detected from the message,
  safe Markdown subset in the chat. Checked against Apertus from `/classes`, `/classes/1` and
  `/sessions/1` in French and German: every request opens `/sessions/1/play`.
- Feedback: "lance moi ma session de révision" opened the session page and told the student
  to click. Fixed (D-64): the "review my gaps" form is submittable by the assistant, page
  data carries skills to review and the open review, code guards resume an unfinished review
  and align navigations with forms. Checked against Apertus with a test student with gaps
  from `/classes`, `/classes/1` and `/sessions/1`: start, then resume, in every run after the
  guard.
- Feedback: the teacher heatmap disagreed with the student's progress (Léa all green, the
  teacher saw 0/100/0/0/100). Cause: the dashboard ignored answers given in reviews, which
  the student's progress counts (D-58). Fixed (D-65); checked on the demo data: both views
  now give 100 % on the five skills for Léa.
- Course translation (TRL-01, D-66): stored translations of session titles, exercise texts
  and document chunks, status-then-translate API, notice in the player, session page and new
  document reader. Checked against Apertus with a German-speaking test student on the French
  fraction session: 7 texts in 4.5 s, document in 4.6 s, then instant; placeholders kept and
  values computed by code. Not yet checked in a browser by a human.
- Found and fixed: `.gitignore` rule `models/` hid `backend/app/models/assistant.py` from
  git since 500d5ba (fresh clones failed to import); committed separately (6a6dd2f).
- Feedback: changing the language did not survive a reload and the model kept the old
  language. Cause: the switcher only called `i18n.changeLanguage`; the account language,
  which the backend gives the model, never changed. Fixed with `PATCH /api/me` and
  `setLanguage` in the auth context; open courses reload in the new language.
- Feedback: the session editor was messy. The generator and the add form are now two tabs of
  one card on the left of the exercise list, and file pickers are visible buttons. Not yet
  checked in a browser by a human.
- Feedback: the dashboard's AI summary ignored the selected session. Cause: the diagnosis was
  pinned to the full-history scope (D-56). It now takes the dashboard's scope (D-67);
  regression tests on the API and the service. `AuthProvider.test.tsx` failed once in three
  runs without related changes: flaky, not investigated yet.
- Feedback: on the "Patate" session (1 student of 21 answered) the summary called the class
  good. Diagnosis prompts v2 add participation and per-student results. Checked against
  Apertus on the dev data: "Patate" now leads with "un seul étudiant sur 21" (an earlier
  wording made it say "two": it read `Student_2` as a count); the fraction session (21
  students) still cites the weakest skills and names students to help.
- Teacher features with Apertus 70B, to build one by one: (1) practice session from the
  results, (2) digest of tutor conversations, (3) review of a hand-written exercise,
  (4) per-student messages for families in their language, (5) lesson plan from a course
  document.
- (1) Practice plan done (STAT-05, D-68). Checked against Apertus on the dev data (fraction
  and "Patate" sessions). Not yet checked in a browser by a human.
