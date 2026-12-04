# Architecture

> Describes the **current** target architecture. Update it whenever the structure
> or data flow changes. Decision rationale lives in [`decisions.md`](decisions.md).

## Repository Structure

```
.
├── CLAUDE.md            # Loads the static agent instructions for Claude Code
├── agents/              # STATIC agent instructions (never modified by agents)
│   ├── INSTRUCTIONS.md  # Coding rules
│   └── CONTEXT.md       # Project brief and where to find things
├── docs/                # All project documentation and tracking
│   ├── README.md        # Documentation index
│   ├── specification.md # Requirements with IDs, priorities and status
│   ├── progress.md      # Current state, open questions, session log
│   ├── decisions.md     # Decision log
│   ├── architecture.md  # This file
│   └── ...              # setup, api, data-model, exercise-format, llm, changelog
├── backend/             # FastAPI + SQLModel + SQLite, managed by uv   (not created yet)
├── frontend/            # React + Vite + TypeScript + Tailwind + Motion (not created yet)
├── scripts/             # Seed data, benchmarks                        (not created yet)
├── compose.yaml         # Application stack                            (not created yet)
├── Dockerfile, dev.sh   # Agent DEV container only, not the app
├── PLAN.md              # Original brainstorm (French, historical; superseded by docs/)
├── subject.txt          # Challenge statement
└── slides.pdf           # Hackathon slides
```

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
                                  (instantiates, computes the solution
                                   by code, rejects inconsistent items)

Student answers
   ├──► [Tutor]: Socratic hints + citations of teacher chunks (BM25)
   └──► attempts ──► [Diagnosis] ──► weak skills + misconceptions
                          ├──► teacher dashboard + class summary
                          └──► [Remediation]: theory reminder + targeted exercises
```

Every LLM call goes through a single client wrapper. The wrapper applies the
privacy layer, handles timeouts and retries, logs the model ID and latency, and
can serve responses from a cache for demos.
