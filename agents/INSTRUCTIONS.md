# Engineering Instructions for LLM Agents

These rules apply to every agent (and human) contributing to this repository.
They are mandatory unless a rule explicitly says otherwise. When a rule conflicts
with speed, prefer the rule; when it truly blocks progress, say so explicitly in
your response instead of silently ignoring it.

---

## 1. Language

- **Everything committed to the repository is written in English**: source code,
  identifiers, comments, docstrings, commit messages, documentation, prompts,
  configuration, test names and log messages.
- The only exception is **user-facing content that is intentionally localized**
  (UI translations in `frontend/src/i18n/`, seed exercises in French, German or
  Italian). Even there, keys and surrounding code stay in English.
- Conversation with the team may happen in French; committed artifacts may not.

---

## 2. Project Layout

Keep this structure. Do not create new top-level folders without a clear reason
documented in `docs/architecture.md`.

```
.
├── agents/              # STATIC instructions for LLM agents: never modified by agents
├── backend/
│   ├── app/
│   │   ├── api/         # FastAPI routers: thin, no business logic
│   │   ├── core/        # Config, security, database session, logging
│   │   ├── models/      # SQLModel tables
│   │   ├── schemas/     # Pydantic request/response and exercise schemas
│   │   ├── services/    # Business logic (pure where possible)
│   │   ├── llm/         # LLM client, agents, prompt templates, RAG
│   │   └── main.py
│   ├── tests/           # Mirrors app/ structure
│   ├── Dockerfile
│   ├── pyproject.toml
│   └── uv.lock
├── frontend/
│   ├── src/
│   │   ├── api/         # Typed API client
│   │   ├── components/  # Reusable UI components
│   │   ├── features/    # Feature folders (auth, exercises, tutor, stats...)
│   │   ├── widgets/     # Interactive exercise widgets
│   │   ├── i18n/
│   │   └── lib/         # Pure helpers
│   ├── Dockerfile
│   └── package.json
├── docs/                # Project documentation (see section 9)
├── scripts/             # Seed data, benchmarks, one-off tooling
├── compose.yaml         # Runs the whole application (see section 6)
└── .env.example
```

> The root `Dockerfile` and `dev.sh` build the **development container for the
> coding agent**. They are not part of the application. Do not modify them as part of
> application work.

### Agent development environment

The coding agent works inside that development container. What it can and cannot do:

| Capability | Status | How |
|---|---|---|
| Python via `uv` | ✅ | `uv sync`, `uv run ...` in `backend/` |
| Node / npm | ✅ | `npm ci`, `npm run ...` in `frontend/` |
| Run dev servers | ✅ | Bind to `0.0.0.0`: backend on port `8000`, Vite on port `5173`. Both are published on the host at `127.0.0.1`. |
| Validate Docker files | ✅ | `docker compose config -q` (works without a Docker daemon) |
| Build / run containers | ❌ | No Docker daemon, on purpose for security. **Ask a human** to run `docker compose up --build` on the host and report the result. |

Never try to work around the missing daemon (mounting the Docker socket,
installing a daemon, using `sudo` to change the environment).

---

## 3. General Code Quality

- **Small, single-purpose units.** A function does one thing. Aim for under
  ~40 lines; split when it grows beyond that.
- **Explicit over clever.** Readable names, no hidden side effects.
- **No magic numbers or magic strings, ever.** Every literal value that carries
  meaning (limits, timeouts, retry counts, sizes, thresholds, durations, model
  IDs, status names, animation timings, breakpoints) must be a **named constant**
  or a config value. Only trivial values whose meaning is obvious in context are
  exempt (`0`, `1`, `-1`, empty string).
  - Python: `UPPER_SNAKE_CASE` module-level constants with a type annotation
    (`MAX_LLM_RETRIES: Final[int] = 2`), grouped in a `constants.py` per package
    when shared. Use `Enum` / `StrEnum` for closed sets of values.
  - TypeScript: `UPPER_SNAKE_CASE` `const` exports, grouped in `constants.ts` per
    feature when shared. Use `as const` objects or union types for closed sets.
  - Values that differ per environment (URLs, secrets, model IDs, limits that ops
    may tune) belong in **config / environment variables**, not in constants.

  ```python
  # Bad
  if len(chunks) > 5: ...
  # Good
  MAX_CONTEXT_CHUNKS: Final[int] = 5
  if len(chunks) > MAX_CONTEXT_CHUNKS: ...
  ```
- **No dead code, no commented-out code, no stray debug prints.**
- **No duplication.** Search the codebase before writing a helper. Reuse or extend it.
- **Separation of concerns.** Routers handle HTTP, services hold logic, models
  hold data. Business logic never lives in routers or React components.
- **Pure functions where possible.** Inject dependencies (DB session, LLM client,
  clock) so the logic can be unit-tested without network or database.
- **Fail loudly and early.** Validate inputs at the boundaries. Never swallow
  exceptions; catch only what you can handle, and log or re-raise the rest.
- **Keep changes focused.** Do not refactor unrelated code in the same change.

---

## 4. Backend Rules (Python / FastAPI)

- Python ≥ 3.11, fully **type-annotated**. `mypy --strict` must pass on `app/`.
- Formatting and linting: **ruff** (format + lint). No warnings left behind.

### Dependencies and environment: `uv` only

- **`uv` manages everything Python**: interpreter, virtual environment and
  dependencies. Do not use `pip`, `pip-tools`, `poetry` or a global Python.
- The virtual environment lives in `backend/.venv` (created by `uv`, git-ignored).
- Dependencies are declared in `pyproject.toml` and locked in `uv.lock`. **Commit
  `uv.lock`.** Never edit it by hand.
- Common commands (run from `backend/`):

  | Task | Command |
  |---|---|
  | Create / sync the venv | `uv sync` |
  | Add a dependency | `uv add <package>` |
  | Add a dev dependency | `uv add --dev <package>` |
  | Remove a dependency | `uv remove <package>` |
  | Run anything in the venv | `uv run <command>` (for example `uv run pytest`) |
  | Run the API locally | `uv run uvicorn app.main:app --reload` |

- Dev tools (`pytest`, `ruff`, `mypy`...) are dev dependencies and are always
  invoked through `uv run`.
- Use **Pydantic models** for every request, response and LLM structured output.
  Never pass raw `dict`s across layers.
- Configuration comes from environment variables via a single settings object
  (`app/core/config.py`). **No secrets in code or in git.** Keep `.env.example`
  up to date.
- Errors: raise domain exceptions in services and map them to HTTP errors in one
  place (exception handlers). Return consistent error bodies.
- Database: access goes through services. Use transactions for multi-step writes.
- Logging: use the `logging` module with structured, meaningful messages. Never
  log passwords, tokens or student personal data.

### Docstrings (mandatory on every function, method and class)

Use Google style:

```python
def instantiate_exercise(template: ExerciseTemplate, rng: random.Random) -> ExerciseInstance:
    """Create a concrete exercise from a parametric template.

    Draws a value for each parameter within its declared range, renders the
    prompt and computes the expected answer from the solution expression.

    Args:
        template: Validated exercise template.
        rng: Random generator, injected for reproducible tests.

    Returns:
        The instantiated exercise, including the computed solution.

    Raises:
        TemplateError: If the solution expression cannot be evaluated.
    """
```

---

## 5. Frontend Rules (React / TypeScript)

- TypeScript in **strict mode**. No `any`. Prefer `unknown` + narrowing.
- Lint and format with **ESLint + Prettier**. No warnings left behind.
- Function components and hooks only. Extract logic into custom hooks or `lib/`
  so it can be tested without rendering.
- All API calls go through the typed client in `src/api/`. Types mirror backend
  schemas.
- All user-visible strings go through **i18n**. No hard-coded UI text.
- Accessibility: semantic HTML, labels on inputs, keyboard navigation, respect
  `prefers-reduced-motion` for animations.
- Document every exported function, hook and component with **TSDoc**:

```ts
/**
 * Fetches the next exercise of a session for the current student.
 *
 * @param sessionId - Identifier of the exercise session.
 * @returns The instantiated exercise, or `null` when the session is complete.
 * @throws {ApiError} When the request fails or the user is not authorized.
 */
export async function fetchNextExercise(sessionId: string): Promise<Exercise | null> { ... }
```

---

## 6. Docker

The application **always runs in Docker**. `docker compose up --build` from the
repository root must start the whole stack with no other manual step besides
creating `.env` from `.env.example`.

- **One service per container**, defined in the root `compose.yaml`:
  - `backend`: FastAPI served by `uvicorn`.
  - `frontend`: production build served by a lightweight web server (for example
    `nginx`), which also reverse-proxies `/api` to `backend`.
- **Backend image:**
  - Based on an official slim Python image.
  - Dependencies installed with `uv sync --frozen --no-dev` from `uv.lock`, using
    the official `uv` binary (`COPY --from=ghcr.io/astral-sh/uv`).
  - Copy `pyproject.toml` and `uv.lock` before the source code, so the dependency
    layer is cached.
- **Frontend image:** a multi-stage build. A Node stage installs with
  `npm ci` and builds, and a minimal runtime stage serves the static files.
- **Run as a non-root user** in every image. Pin base image versions (no `latest`).
- **Configuration through environment variables** only (`env_file: .env`). No
  secrets baked into images. Keep `.env.example` complete and documented.
- **Persistent data** (SQLite database, uploaded documents) lives in **named
  volumes**, never in the image layer.
- Add a `healthcheck` for each service and a `/health` endpoint in the backend.
- Maintain a `.dockerignore` per build context (`.venv`, `node_modules`, `.env`,
  caches, tests artifacts).
- Ports, service names and volume paths are defined once (compose and env), not
  repeated as magic values in code.
- Any change to Dockerfiles or `compose.yaml` must be reflected in `docs/setup.md`.

---

## 7. LLM and AI Rules

- **The default model is Apertus** (`swiss-ai/apertus-v1.5-*`) through the Public AI
  OpenAI-compatible API. Model IDs live in config, never hard-coded in logic.
- **Prompts live in dedicated files** under `backend/app/llm/prompts/`, versioned
  and documented. No large prompt strings inline in business logic.
- **Every structured LLM output is validated** against a Pydantic schema. On
  failure, retry at most twice with the validation error fed back, then fail cleanly.
- **The LLM never computes ground truth.** Expected answers are computed by code
  (`sympy` / `simpleeval`). **Never use `eval` or `exec`** on LLM or user input.
- **Privacy layer is mandatory.** Student names, emails and other identifiers are
  pseudonymized before any text is sent to a model. Use the shared helper and do
  not bypass it.
- The tutor agent must **guide, not give answers**, and cite teacher documents by
  chunk ID when it uses them.
- All LLM calls go through one client wrapper that handles timeouts, retries,
  logging of model ID and latency, and an optional response cache (for demos).
- In tests, **mock the LLM client**. Unit tests must never hit the network.

---

## 8. Testing

- **Write unit tests whenever possible.** Every service function and every pure
  helper gets tests; every bug fix gets a regression test.
- Backend: **pytest** (+ `pytest-asyncio` if needed), run with `uv run pytest`.
  Use an in-memory SQLite database and fixtures. Test layout mirrors `app/`.
- Frontend: **Vitest** + React Testing Library for hooks, helpers and key
  components.
- Test behavior, not implementation. Cover the happy path, edge cases and
  error cases.
- Name tests after the expected behavior:
  `test_instantiate_exercise_raises_on_invalid_expression`.
- Tests must be deterministic: inject random seeds and clocks.
- If something cannot reasonably be unit-tested (for example, an animation), state
  why in the change description.

---

## 9. Documentation (`docs/`)

The `docs/` folder is the source of truth for the project. Expected files:

| File | Content |
|---|---|
| `docs/README.md` | Index of the documentation |
| `docs/specification.md` | Requirements with IDs, priorities and **status**: the project tracker |
| `docs/progress.md` | Current state, next steps, open questions, session log |
| `docs/decisions.md` | Append-only decision log with rationale |
| `docs/architecture.md` | Repository structure, components, data flow, agent pipeline |
| `docs/setup.md` | How to configure and run the project with Docker, local dev with `uv`, and how to run tests |
| `docs/api.md` | Backend endpoints: method, path, auth, request and response |
| `docs/data-model.md` | Database tables and relations |
| `docs/exercise-format.md` | Exercise JSON template specification with examples |
| `docs/llm.md` | Models used, agents, prompts, privacy layer, known limitations |
| `docs/changelog.md` | Notable changes, newest first |

Rules:
- **Before every commit, update `docs/`** so it reflects the change: new or
  changed endpoints, schemas, configuration, setup steps, architecture
  decisions, and a `changelog.md` entry.
- When a change implements, starts or drops a requirement, update its `Status` in
  `docs/specification.md` and reference its ID in the commit message body.
- **Multi-session continuity:** at the start of a session, read
  `docs/progress.md`, then the relevant parts of `docs/specification.md` and
  `docs/decisions.md`. At the end, update *Current State* and append to
  *Session Log* in `docs/progress.md`. Record every new architectural or
  product decision in `docs/decisions.md` (append-only) instead of
  re-discussing settled ones.
- **Never modify files in `agents/`.** They are static instructions loaded into
  every agent's context. All evolving information belongs in `docs/`. Only a
  human may change `agents/`, and only on explicit request.
- Documentation describes the **current** state. Remove outdated content instead
  of piling on.
- The root `README.md` stays short: what the project is, a quick start, and a link
  to `docs/`.

---

## 10. Security

- Passwords are hashed with **argon2** (`argon2-cffi`). Never store or log them in
  plain text.
- Session cookies: `HttpOnly`, `SameSite=Lax`, `Secure` in production.
- Enforce authorization on every endpoint (teacher vs student, class membership).
  Check it in services, not only in the UI.
- Validate and size-limit every upload. Never trust file names or MIME types.
- Never commit secrets, `.env` files, API keys or real personal data.

---

## 11. Git Workflow

Before **every** commit, in this order:
1. Format and lint (`uv run ruff format`, `uv run ruff check`, `uv run mypy app`,
   `npm run lint`, `npm run format`).
2. Run the tests (`uv run pytest`, `npm test`). **Do not commit with failing tests.**
3. If Dockerfiles, `compose.yaml` or dependencies changed: run
   `docker compose config -q`, then **ask a human** to confirm that
   `docker compose up --build` works on the host (the agent has no Docker daemon).
4. **Update `docs/`**, including `docs/changelog.md`.
5. Review the diff: no secrets, no debug code, no unrelated changes.

Commit conventions:
- **Conventional Commits**: `feat:`, `fix:`, `refactor:`, `test:`, `docs:`, `chore:`.
- One logical change per commit, with an imperative subject under 72 characters,
  for example `feat(tutor): cite teacher document chunks in answers`.
- Commit or push only when a human asks for it.

---

## 12. Definition of Done

A change is done when:
- [ ] The code follows the rules above and is fully typed.
- [ ] Every new or changed function has a docstring or TSDoc comment.
- [ ] No magic numbers or strings: named constants or config only.
- [ ] Python dependencies are managed with `uv` and `uv.lock` is committed.
- [ ] `docker compose config -q` passes, and if Docker files changed, a human
      confirmed that `docker compose up --build` works.
- [ ] Unit tests exist where possible, and the whole suite passes.
- [ ] Lint, format and type checks pass.
- [ ] `docs/` is updated, including the changelog.
- [ ] Everything committed is in English.
