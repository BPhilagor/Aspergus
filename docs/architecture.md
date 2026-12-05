# Architecture

> Describes the **current** target architecture. Update it whenever the structure
> or data flow changes. Decision rationale lives in [`decisions.md`](decisions.md).

## Repository Structure

```
.
├── README.md            # Short intro and quick start
├── CLAUDE.md            # Loads the static agent instructions for Claude Code
├── agents/              # STATIC agent instructions (never modified by agents)
├── docs/                # All project documentation and tracking (see README.md)
├── backend/             # FastAPI + SQLModel + SQLite, managed by uv
│   ├── app/
│   │   ├── main.py      # App factory: routers, exception handlers, startup (create tables)
│   │   ├── api/         # Thin routers, one per feature (auth ... stats, remediation),
│   │   │                #   errors.py (error mapping), sse.py (server-sent events)
│   │   ├── core/        # config, database, security, clock, logging, safe expressions
│   │   ├── models/      # Tables: users, classes, sessions, attempts, documents, assistant,
│   │   │                #   generation runs, remediations
│   │   ├── schemas/     # Pydantic I/O schemas and the exercise template format
│   │   ├── services/    # Logic: sessions, solving, documents, citations, assistant (+ pages, actions, site map, tutor rules), generator,
│   │   │                #   verifier, stats, diagnosis, remediation, privacy, translation (+ store)...
│   │   ├── llm/         # LLM client, privacy layer, prompts/, retrieval, structured outputs
│   │   ├── demo/        # Demo content and seed script (python -m app.demo.seed, D-45)
│   │   └── bench/       # Model benchmark on our tasks (python -m app.bench.run, APX-02)
│   ├── tests/           # pytest, mirrors app/ (api, core, services, llm, demo, bench)
│   └── Dockerfile
├── frontend/            # React 19 + Vite + TypeScript (strict) + Tailwind 4 + Motion
│   ├── src/
│   │   ├── api/         # Typed fetch client and endpoint functions (types mirror backend)
│   │   ├── components/  # Layout, Button, FormField, ErrorMessage, SentToModelDetails...
│   │   ├── features/    # auth, classes, sessions, player, documents, assistant, tutor (citations), generation,
│   │   │                #   stats (dashboard, progress), remediation
│   │   ├── i18n/        # i18next setup and FR/DE/IT/EN locales
│   │   ├── lib/         # Constants and pure helpers
│   │   └── test/        # Vitest setup
│   ├── nginx/           # nginx config template (SPA + /api reverse proxy)
│   └── Dockerfile
├── compose.yaml         # Application stack (backend + frontend, volume app-data)
├── .env.example         # Every configuration variable, documented
├── Dockerfile, dev.sh   # Agent DEV container only, not the app
├── PLAN.md              # Original brainstorm (French, historical; superseded by docs/)
├── subject.txt          # Challenge statement
└── slides.pdf           # Hackathon slides
```

## Backend Layers

```
HTTP request ─► api/ (router: parse, auth deps) ─► services/ (logic, authorization)
                     │                                   │
                     └── api/errors.py ◄── DomainError ──┘   models/ + core/database
```

- Routers only parse input, resolve the current user (`api/deps.py`) and call a service.
- Services raise `DomainError` subclasses; `api/errors.py` maps them to HTTP
  statuses and the common `{code, message, details}` body.
- Authorization lives in services (`ensure_role`, `get_class_for_user`, `get_owned_class`).
- Time (`core/clock.py`) and randomness (`random.Random`) are injected for tests.
- The exercise engine (`services/exercise_engine.py`) is pure: validate → instantiate
  → check answer, with expressions evaluated by `core/expressions.py` (simpleeval).
- Course translation (D-66): `services/translation.py` calls the model and stores texts;
  `services/translation_store.py` only reads them, so serving an exercise
  (`solving.rebuild_instance` with a `template_localizer`) never waits for the model.

## Runtime Overview

```
Browser ──► frontend (nginx, React SPA) ──/api──► backend (FastAPI)
                                                    ├── SQLite (volume)
                                                    ├── uploads (volume)
                                                    └── LLM client ──► Public AI API (Apertus)
                                                          ▲
                                                 privacy layer (pseudonymization)
```

## Agent Pipeline

```
Teacher: documents + objectives
   │
   ▼
[Generator] ──► JSON templates ──► [Verifier] ──► teacher review ──► published session
     ▲            (structured      (schema, 20 sample draws,      (approve / edit /
     │             output, ≤ 2     solution computed by code,      delete, GEN-04)
     └─ 1 repair ── retries)       answer not in prompt...)
        round with the issues

Student answers
   ├──► [Assistant] on every page: planner (read_page / search_course tools,
   │      navigate + fill_form actions) → streamed reply; tutor rules next to an
   │      exercise: Socratic hints + citations of teacher chunks (BM25)
   └──► attempts ──► [Diagnosis] ──► weak skills + misconceptions
                          ├──► teacher dashboard + class summary
                          ├──► [Practice plan] ──► draft session ──► [Generator]
                          └──► [Remediation]: theory reminder + targeted exercises
```

Attempts are grouped per **round** (D-54): the player serves one exercise per round, lists
them with their status, and lets the student re-read the answered ones (D-55). Dashboards
read a single session: the teacher's dashboard the one answered last by default (D-56), and
the student's page the session they opened, including the reviews started from it (D-58).
Course documents belong to a session, and the assistant, the generator and the reminder only
retrieve from that session's documents (a review uses its source session's). The diagnosis
and the practice plan read the session shown on the dashboard (D-67, D-68).

Every LLM call goes through a single client wrapper (`app/llm/client.py`, details in
[`llm.md`](llm.md)). The wrapper applies the
privacy layer, handles timeouts and retries, logs the model ID and latency, and
can serve responses from a cache for demos.

## Performance (NFR-05)

Measured on 2026-12-04 in the dev container (uvicorn `--reload`, SQLite, demo class of 20
students and 111 answers, 20 requests each):

| Endpoint | Median (ms) | p95 (ms) |
|---|---|---|
| `GET /classes/{id}/stats` (one session, every student × skill) | 1.9 | 2.3 |
| `GET /sessions/{id}/exercises` | 2.0 | 2.4 |
| `POST /sessions/{id}/next` | 1.6 | 1.8 |
| `GET /sessions/{id}/overview` (rebuilds each answered instance) | 4.6 | 5.2 |
| `GET /classes/{id}/stats/me` (now `GET /sessions/{id}/progress`), `/tutor-replies`, `/feedback/export`, `/preview` | ≤ 4.1 | ≤ 4.7 |

All far below the 300 ms target. The tutor's time to first token is logged
(`first_token_ms`) and still has to be measured with the real API.

## Global assistant (D-60, D-61, D-62)

`AssistantProvider` wraps the logged-in layout: it holds the conversation, the current
path, the attempt shown by the player (`useAssistantAttempt`) and a **form registry**.
Shared forms keep their state in `useSharedForm(id, initial)`, which registers the form
while it is mounted; the assistant's `fill_form` actions go through the registry, are
checked against the field kinds again, and mark the filled fields (violet ring and a
notice) until the user edits them. A fill for a form of another page waits in the
registry and is applied when that form appears after the `navigate` action. The backend
side is described in `llm.md` (planner, tools, action checks, streamed reply).

```
Browser                                   Backend
AssistantDock ─ message, page, forms ──►  /assistant/stream
                                            ├─ read_page(current)  (services, access rules)
                                            ├─ planner JSON ⇄ tools (read_page, search_course)
              ◄── status events ───────────┤
              ◄── actions (checked) ───────┤  check_actions (site map, form fields)
navigate / fill shared forms               ├─ reply stream (tutor rules on the player)
              ◄── delta events, done ──────┘  store assistantmessage
```

