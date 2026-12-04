# Project Context for LLM Agents

> **This file is static.** Agents must never modify anything in `agents/`. All
> evolving information (state, decisions, progress, architecture) lives in `docs/`.

## Project Brief

- **Event:** Swiss {ai} Weeks: Lausanne Hackathon, 2026-12-04 / 05.
- **Challenge:** *Public AI*: "What can you build on public AI infrastructure that
  you could (or would) never build on a private API?"
- **Product:** a learning platform for schools. Teachers create exercise
  sessions (with optional course documents), and students solve them with an
  Apertus-based tutor. The app diagnoses gaps per skill and proposes remediation.
- **Deadline:** code freeze and submission **Sat 2026-12-05 14:00**.
- **Judged on:** public value delivered (not polish), functionality, agentic depth,
  originality, UX, impact. Separate prize for best use of Apertus.

## Where to Find Things

| Need | File |
|---|---|
| How to write code (mandatory rules) | `agents/INSTRUCTIONS.md` |
| What to build, priorities, requirement status | `docs/specification.md` |
| Current state, next steps, open questions, session log | `docs/progress.md` |
| Settled decisions and their rationale | `docs/decisions.md` |
| Repository structure and architecture | `docs/architecture.md` |
| Documentation index | `docs/README.md` |
| Challenge statement | `subject.txt` |

## Session Protocol

1. **Start:** read `docs/progress.md`, then the relevant parts of
   `docs/specification.md` and `docs/decisions.md`.
2. **During:** follow `agents/INSTRUCTIONS.md`. Do not re-discuss decisions that
   are `Active` in `docs/decisions.md`; record new ones there.
3. **End:** update requirement statuses in `docs/specification.md`, update
   *Current State* and append to *Session Log* in `docs/progress.md`.
