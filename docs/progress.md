# Progress Tracker

Read at the start of every session. At the end of every session, update
**Current State** and append an entry to **Session Log**. Requirement statuses
are tracked in [`specification.md`](specification.md).

---

## Current State

- **Phase:** M0 nearly done (API key and latency not tested yet); M1 started.
- **Done:** backend skeleton (config, DB, errors, `/health`), AUTH-01..05, CLS-01..04,
  exercise format v1 and engine (FMT-01/03/04/05/07), frontend skeleton with i18n,
  login/register (UI-01) and classes pages, Dockerfiles, `compose.yaml`, `.env.example`,
  docs (`setup`, `api`, `data-model`, `exercise-format`).
- **Checks:** backend 57 tests, ruff and `mypy --strict` clean; frontend 16 tests,
  ESLint, Prettier, `tsc` and `vite build` clean; `docker compose config -q` passes;
  manual smoke test of register → create class through the Vite proxy.
- **In progress:** none.
- **Next steps:**
  1. **Human:** run `docker compose up --build` on the host and report the result (NFR-01).
  2. Test the Public AI API key and measure 8b vs 70b latency (Q-04, Q-05, D-08), then
     write the LLM client wrapper (timeouts, retries, model ID and latency logs, cache).
  3. Sessions and exercises (SES-01..03): `exercise_session` and `exercise` tables, manual
     form and JSON import using `parse_template`.
  4. Solving (SOLVE-01..04): next instance, server-side check, `attempt` table, player UI.
  5. Documents and BM25 retrieval (DOC-01..04), then the tutor (TUT-01..03).
- **Blockers:** no API key in the agent environment yet.
- **Notes:** "Apertus Learning" is a placeholder name in the UI until Q-02 is settled.
  In the agent container, use `npx -y npm@10 install` (npm 9 crashes, see `setup.md`).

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
