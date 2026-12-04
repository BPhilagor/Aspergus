# Progress Tracker

Read at the start of every session. At the end of every session, update
**Current State** and append an entry to **Session Log**. Requirement statuses
are tracked in [`specification.md`](specification.md).

---

## Current State

- **Phase:** M0, Foundations (not started)
- **Done:** project vision, coding rules (`agents/INSTRUCTIONS.md`),
  specification, dev container (uv, docker CLI, ports 8000/5173).
- **In progress:** none.
- **Next steps:**
  1. Scaffold `backend/` (uv project, FastAPI, `/health`, config, DB) and `frontend/` (Vite React TS).
  2. Write `compose.yaml`, Dockerfiles, `.env.example`; validate with `docker compose config -q`.
  3. Test the Public AI API key; measure 8b vs 70b latency (Q-05, D-08).
  4. Freeze the exercise format in `docs/exercise-format.md`.
- **Blockers:** none.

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
