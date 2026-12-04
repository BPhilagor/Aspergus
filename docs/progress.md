# Progress Tracker

Read at the start of every session. At the end of every session, update
**Current State** and append an entry to **Session Log**. Requirement statuses
are tracked in [`specification.md`](specification.md).

---

## Current State

- **Phase:** M1 (core loop) in progress. M0 still misses the API key test and latency
  measurement.
- **Done:** AUTH-01..05, CLS-01..04, FMT (v1), SES-01/03/05, SOLVE-01..05; UI-01, class page,
  session editor (UI-03 without generation) and exercise player (UI-07 without tutor/widgets).
- **Checks:** backend 73 tests, ruff and `mypy --strict` clean; frontend 24 tests, ESLint,
  Prettier, `tsc` and `vite build` clean; manual end-to-end run through the Vite proxy
  (author → publish → join → hint → answer → done).
- **In progress:** none.
- **Next steps:**
  1. **Human:** run `docker compose up --build` on the host (NFR-01), and provide a
     `PUBLICAI_API_KEY`.
  2. LLM client wrapper (timeouts, retries, model ID and latency logs, cache) with the privacy
     layer (PRIV-01); measure 8b vs 70b (Q-04, Q-05, D-08).
  3. Documents (DOC-01..04): upload, text extraction, chunks, BM25 retrieval.
  4. Tutor (TUT-01..03, TUT-06) in the player, then generation (GEN-01..04).
  5. Statistics (STAT-01/02/04) from the `attempt` table, then remediation (REM).
- **Blockers:** no API key in the agent environment yet (LLM features can be built against a
  mocked client).
- **Notes:** "Apertus Learning" is a placeholder name until Q-02 is settled. In the agent
  container, use `npx -y npm@10 install` (npm 9 crashes, see `setup.md`). Git has no identity
  in the container; the previous commit reused the author of the setup commit.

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
