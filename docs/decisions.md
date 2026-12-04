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
| D-22 | 2026-12-04 | Toolchain pinned to the agent container's **Node 20.19**: TypeScript `~6.0` (typescript-eslint does not support TS 7 yet), ESLint 9 (eslint-plugin-jsx-a11y does not support ESLint 10), Vitest 4 and jsdom 26 (Vitest 5 and jsdom 31 need Node 22). The frontend image builds with Node 22. Backend: Python 3.13 | Keep `npm test` runnable in the agent container without changing it (D-20) | Active |
| D-23 | 2026-12-04 | Schema created at startup with `SQLModel.metadata.create_all`; **no migration tool** | Hackathon scope; data can be reset with the seed script | Active |
| D-24 | 2026-12-04 | Login sessions are **stored in the database** (`authsession`), and only the SHA-256 of the random cookie token is kept | Logout and expiry really invalidate sessions (AUTH-03); a database leak does not leak usable tokens | Active |
| D-25 | 2026-12-04 | All backend routes live under **`/api`**, also in the backend itself; nginx (`nginx-unprivileged`, envsubst template) and the Vite dev server proxy `/api/` unchanged. `/health` is also served without the prefix | Same URLs in dev and production; same-origin cookies, so no CORS | Active |
| D-26 | 2026-12-04 | Exercise format v1: param kinds `int` and `choice`, `derived` values, `constraints` (redraw), snake_case widget kinds, unknown fields rejected, dry run of 20 draws at validation. Numeric answers accept `,` decimals, fractions and `'` thousands separators | Expressive enough for LLM-generated templates while keeping the solution computed by code; Swiss input habits (see `exercise-format.md`) | Active |
| D-27 | 2026-12-04 | A class the caller cannot see returns **404**, not 403. A wrong role on a role-restricted endpoint returns 403 | Does not leak which class IDs exist (CLS-04) while keeping AUTH-05 | Active |
| D-28 | 2026-12-04 | A served exercise is an `attempt` row holding a **random seed**; the instance is rebuilt from the seed to give hints and check the answer | No instance table, no solution stored client-side, identical values and option order on resume | Active |
| D-29 | 2026-12-04 | In a session, a student answers **each exercise once**, in order; a wrong answer shows the expected answer and the explanation. Extra practice comes from remediation (REM) | Simple, clean statistics for STAT; remediation is the retry path | Active |
| D-30 | 2026-12-04 | Editing an exercise **deletes its unanswered attempts**; answered attempts are kept | Pending instances would no longer match the new template | Active |
| D-31 | 2026-12-04 | Manual authoring (SES-02) is a **JSON editor pre-filled with an example**, plus `.json` import; a guided form may follow if time allows | Covers every format feature at once; teachers will mostly use generation (GEN) | Active |
| D-32 | 2026-12-04 | Retrieval uses **BM25Plus** with accent folding, drops chunks sharing no token with the query, and builds the query from the exercise prompt, skill words, teacher hints and question | BM25Okapi scores every chunk at zero on one-chunk corpora; hints and skills bridge the language gap when students ask in another language (TUT-04) | Active |
| D-33 | 2026-12-04 | While an exercise is pending, the tutor **never receives the solution or explanation**, and numbers equal to the solution are **redacted** from its reply; after the answer it receives both | The model cannot leak what it does not know; the redaction catches answers it computes itself (TUT-02, TUT-06) | Active |
| D-34 | 2026-12-04 | Pseudonyms are `Student_<user id>` and `Teacher`; the `Pseudonymizer` is a **mandatory argument** of `LLMClient.complete` | Stable within a class, easy to re-identify in the UI; the privacy layer cannot be skipped by mistake (PRIV-01) | Active |
| D-35 | 2026-12-04 | Chunk citations use the label `doc:<document_id>#<chunk index>`; the backend keeps only labels of chunks actually given to the model | Short, unambiguous labels the model can copy; invented citations are dropped | Active |
| D-36 | 2026-12-04 | The demo cache is a **file cache keyed by the sanitized request**, modes `off`, `read`, `read_write` | No personal data in cache files; reproducible demo without network (DEMO-02) | Active |
| D-37 | 2026-12-04 | The generator asks for **raw templates** in one structured batch, verifies **each one by code**, and sends only the rejected ones back for **one repair round**; if the repair call fails, accepted templates are kept | One bad item does not cost a full regeneration; bounded latency and cost on the 70b model | Active |
| D-38 | 2026-12-04 | Beyond schema and dry run, the verifier checks on 20 sample draws: requested language and type, answers with at most 2 decimals unless a tolerance is set, answer absent from the prompt, distinct MCQ options, no duplicate prompt in a run | These are the failure modes that make an LLM exercise unusable even when it computes; all are decidable by code (GEN-02) | Active |
| D-39 | 2026-12-04 | Each generation is stored as a **`generationrun`** (model, prompt version, pseudonymized request, rejected items) linked to its exercises; approval is a dedicated endpoint that keeps the template unchanged | Traceability for the teacher review and the open feedback dataset (FB-02); approving does not count as an edit | Active |
| D-40 | 2026-12-04 | Long reference texts with JSON examples are **prompt assets** (raw files under `app/llm/prompts/`) inserted with `load_prompt_asset`, not prompt templates | Their braces would clash with `{placeholder}` rendering | Active |
| D-41 | 2026-12-04 | **Mastery** = mean score of the last 5 answered attempts per skill (wrong 0; correct 1 − 0.15 per hint, floor 0.5); bands weak < 0.5 ≤ developing < 0.8 ≤ mastered. Class mastery = mean of students' masteries | Simple, explainable to teachers, rewards autonomy, and recovers after remediation (REM-03) | Active |
| D-42 | 2026-12-04 | Statistics are computed **on request** from attempts (no aggregate tables); the dashboard uses a table heatmap and CSS bars, **no chart library** for now | Class sizes are small; avoids a dependency and keeps values readable as text (accessibility) | Active |
| D-43 | 2026-12-04 | The diagnosis is **on demand and not stored**; it uses the generation model and receives only statistics computed by code | Fresh after each lesson; no stale summaries; the model cannot invent numbers it was not given | Active |
