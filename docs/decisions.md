# Decision Log

Decisions are final unless a later entry supersedes them. Do not re-discuss them
without a new reason. To change a decision, append a new entry and mark the old
one `Superseded by D-xx`. Never delete entries.

| ID | Date | Decision | Rationale | Status |
|---|---|---|---|---|
| D-01 | 2026-12-04 | Challenge: **Public AI**. Product: a learning platform for schools | Schools are named in the challenge, and Apertus is itself meant as "a learning instrument" | Active |
| D-02 | 2026-12-04 | Pitch around 3 pillars: serve the public, privacy layer, open feedback dataset | Answers "what would you never build on a private API" and covers all 3 challenge tracks | Active |
| D-03 | 2026-12-04 | Two roles only: teacher and student. Students join with a class code | Minimal auth surface for a hackathon | Active |
| D-04 | 2026-12-04 | Backend: **Python, FastAPI, SQLModel, SQLite** | Fast to build; Pydantic validates LLM output; SQLite needs no setup | Active |
| D-05 | 2026-12-04 | Python tooling: **uv** (venv in `backend/.venv`, `uv.lock` committed) | Reproducible and fast; team choice | Active |
| D-06 | 2026-12-04 | Frontend: **React, Vite, TypeScript (strict), Tailwind, Motion**, i18next, recharts, mafs/function-plot | Known ecosystem; fluid animations at low cost | Active |
| D-07 | 2026-12-04 | The app runs in **Docker Compose** (backend + nginx frontend); persistent data in named volumes | Reproducibility for the jury | Active |
| D-08 | 2026-12-04 | LLM: **Apertus** via the Public AI OpenAI-compatible API; model IDs in config. Default: `-70b` for generation and diagnosis, `-8b` for chat (to confirm by measurement, Q-05) | Challenge requirement; latency trade-off | Active |
| D-09 | 2026-12-04 | Retrieval: **BM25** (`rank_bm25`) on paragraph chunks; no embeddings | Teacher docs are small; no dependency on an unknown embeddings endpoint | Active |
| D-10 | 2026-12-04 | Exercises are **parametric JSON templates**; **code computes solutions** (sympy/simpleeval, never `eval`) | Correctness guaranteed; unlimited variations | Active |
| D-11 | 2026-12-04 | Every exercise has a **skill tag**; MCQ distractors may carry misconception tags | Enables stats, diagnosis and remediation | Active |
| D-12 | 2026-12-04 | Tutor is **Socratic**: never gives the final answer, cites documents | Pedagogical value; counters "AI does the homework" | Active |
| D-13 | 2026-12-04 | Interactive exercises use a **closed catalog of 2–3 widgets**, inspired by Brilliant but our own design | Feasible in 24 h, still impressive | Active |
| D-14 | 2026-12-04 | Auth: argon2 + HttpOnly session cookie. No password reset or email verification | Scores no points; saves time | Active |
| D-15 | 2026-12-04 | **Mandatory privacy layer**: pseudonymize students before every LLM call | Core of the "missing layer" pitch; minors' data | Active |
| D-16 | 2026-12-04 | Teacher feedback is exported as an **open JSONL dataset** | The "Improve the utility" track | Active |
| D-17 | 2026-12-04 | **English** for all code, docs, prompts and commits; UI localized FR/DE/IT | Team rule | Active |
| D-18 | 2026-12-04 | No magic numbers: named constants or config | Team rule | Active |
| D-19 | 2026-12-04 | `docs/` updated before every commit; unit tests whenever possible; every function documented | Team rule; multi-session continuity | Active |
| D-20 | 2026-12-04 | Agent dev container has uv, Node and the Docker CLI but **no Docker daemon**; humans run `docker compose up` on the host | Security (no socket mount) | Active |
| D-21 | 2026-12-04 | `agents/` holds **static instructions only** and is never modified by agents. All tracking (state, decisions, progress) lives in `docs/` | Avoids reloading agent context; one place for tracking | Active |
