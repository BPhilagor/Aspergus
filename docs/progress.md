# Progress Tracker

Read at the start of every session. At the end of every session, update
**Current State** and append an entry to **Session Log**. Requirement statuses
are tracked in [`specification.md`](specification.md).

---

## Current State

- **Phase:** all P0 features and FB done (except tests with the real API); benchmark and polish next.
- **Done:** AUTH, CLS, FMT v1, SES-01/03/05, SOLVE-01..05, DOC-01..05, TUT-01..03/06,
  PRIV-01/02/04, DEMO-02, GEN-01..05, STAT-01..04, REM-01..03, FB-01..03, DEMO-01, LLM client and structured outputs; UI: login, classes,
  class page with documents, student progress and "Review my gaps", review page, session editor with "Generate with Apertus"
  and approval, class dashboard with AI summary, tutor reply review and dataset export, player with tutor panel.
- **Checks:** backend 157 tests, ruff and `mypy --strict` clean; frontend 40 tests, ESLint,
  Prettier, `tsc` and `vite build` clean; `docker compose config -q` passes.
  **The tutor, generator, diagnosis and reminder have never talked to the real API** (no key yet).
- **In progress:** none.
- **Next steps:**
  1. **Human:** provide `PUBLICAI_API_KEY`, run `docker compose up --build` (NFR-01).
  2. With the key: check the request format, measure 8b vs 70b (Q-04, Q-05), try the tutor and
     the generator (how many templates pass the verifier first time? tune `generator_system`).
  3. Benchmark (APX-02/03) once the key works.
  4. Polish: widgets (FMT-06), streaming (TUT-05), demo rehearsal with the cache (DEMO-02).
- **Blockers:** no API key in the agent environment.
- **Notes:** "Apertus Learning" is a placeholder name until Q-02 is settled. In the agent
  container, use `npx -y npm@10 install` (npm 9 crashes, see `setup.md`). Git has no identity
  in the container; commits reuse the author of the setup commit.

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
- **Next:** see Current State. The database schema changed: delete old SQLite files.
