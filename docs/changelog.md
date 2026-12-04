# Changelog

Notable changes, newest first.

## 2026-12-04: Exercise sessions and solving
- **Sessions (SES-01, 03, 05):** create, edit, publish and unpublish sessions in a class; add
  exercises from a JSON editor or a `.json` import (all or nothing, errors located by index);
  preview a random instance with its solution; delete exercises.
- **Solving (SOLVE-01..05):** students start or resume published sessions, get one exercise at
  a time with on-demand hints, answers checked server-side, animated feedback with the
  explanation, an animated progress bar and a final score. Every attempt is stored
  (seed, values, answer, correctness, misconception, hints, timing).
- **Frontend:** class page (sessions, students), session editor (UI-03) and exercise
  player (UI-07); FR/DE/IT/EN translations.
- Decisions D-28..D-31.

## 2026-12-04: M0 foundations and first core features
- **Backend** (`backend/`, uv, Python 3.13): FastAPI app under `/api`, settings from
  environment, SQLite through SQLModel, consistent error bodies, `/health`.
- **Auth (AUTH-01..05):** register, login, logout, `/me`; argon2 hashes; database-backed
  sessions with an HttpOnly, SameSite=Lax cookie; teacher and student roles.
- **Classes (CLS-01..04):** create with a unique join code, join, list classes and students,
  visibility checks.
- **Exercise format v1 (FMT-01, 03, 04, 05, 07):** `numeric` and `mcq` templates, parameters,
  derived values, constraints, safe expressions (simpleeval), field-level validation, dry run,
  instantiation and answer checking (`docs/exercise-format.md`).
- **Frontend** (`frontend/`): React + Vite + TypeScript strict + Tailwind + Motion, typed API
  client, i18n FR/DE/IT/EN, login/register (UI-01) and classes pages; ESLint, Prettier, Vitest.
- **Docker:** `backend` and `frontend` (nginx) images, `compose.yaml` with the `app-data`
  volume and healthchecks, `.env.example`.
- **Docs:** `setup.md`, `api.md`, `data-model.md`, `exercise-format.md`; decisions D-22..D-27.

## 2026-12-04: Project setup
- Added the agent coding rules (`agents/INSTRUCTIONS.md`) and the static project brief (`agents/CONTEXT.md`), loaded through `CLAUDE.md`.
- Added the project documentation and tracking: specification, progress tracker, decision log, architecture, documentation index.
- Dev container: added `uv`, the Docker CLI and compose (no daemon), and published dev ports 8000/5173 on localhost.
- Added `.gitignore`; removed `opencode.json`.
