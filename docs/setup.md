# Setup

## Run the application (Docker)

Requirements: Docker with Compose v2.

```bash
cp .env.example .env          # then set PUBLICAI_API_KEY
docker compose up --build
```

Open <http://localhost:8080> (change it with `FRONTEND_PORT` in `.env`).

| Service | Image | Role | Healthcheck |
|---|---|---|---|
| `backend` | `python:3.13.5-slim-bookworm` + `uv` | FastAPI on port 8000 (internal only), user `app` (uid 10001) | `GET /health` |
| `frontend` | `node:22.12.0-alpine` (build) → `nginxinc/nginx-unprivileged:1.27.3-alpine` | Serves the SPA on port 8080 and proxies `/api/` to `backend` | `GET /` |

- **Persistent data:** the named volume `app-data` is mounted at `/data` in
  `backend`. It holds the SQLite database (`/data/app.sqlite3`) and uploads
  (`/data/uploads`). Compose sets `DATABASE_URL` and `UPLOAD_DIR` to these paths.
  Reset everything with `docker compose down -v`.
- **nginx settings** come from `.env`: `NGINX_CLIENT_MAX_BODY_SIZE` (keep it a bit
  larger than `MAX_UPLOAD_BYTES`) and `NGINX_PROXY_READ_TIMEOUT` (slow LLM calls).
  The template is `frontend/nginx/default.conf.template`.
- The tables are created at backend startup (`SQLModel.metadata.create_all`, D-23).

Check the compose file without a Docker daemon: `docker compose config -q`
(needs a `.env`, for example a copy of `.env.example`).

## Configuration

Every variable is documented in [`.env.example`](../.env.example) and maps to a
field of `backend/app/core/config.py`. Secrets (`PUBLICAI_API_KEY`) live only in
`.env`, which git ignores.

### Local model (llama.cpp)

Any OpenAI-compatible server works, for example `llama-server` (llama.cpp) on an AMD iGPU:

```bash
docker run --rm -it --device /dev/dri \
  --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" \
  --security-opt label=disable -v ./models:/models:ro -p 172.18.0.1:8080:8080 \
  ghcr.io/ggml-org/llama.cpp:server-vulkan -m /models/<model>.gguf --alias local/<model> \
  --ctx-size 32768 --chat-template-kwargs '{"enable_thinking":false}' --host 0.0.0.0 --port 8080
```

Then set `PUBLICAI_BASE_URL=http://<address reachable from the backend>:8080/v1`, any non-empty
`PUBLICAI_API_KEY`, every `LLM_MODEL_*` to the alias and a longer `LLM_TIMEOUT_SECONDS` (300).
Publish the port on the Docker bridge address (here `172.18.0.1`), not `127.0.0.1`, so that
containers reach it without exposing it to the local network. Turn off "thinking" for
reasoning models: it would use up the assistant's token budget. The model directory stays out of git.

## Demo data (DEMO-01)

Seed a demo class (a teacher, 20 students, a fractions course, a published session and
111 answers with clear gaps) on an empty database:

```bash
docker compose exec -e DEMO_PASSWORD=choose-one backend python -m app.demo.seed
# local development: cd backend && DEMO_PASSWORD=choose-one uv run python -m app.demo.seed
```

Without `DEMO_PASSWORD`, a random password is generated. The script prints the logins
(`teacher@demo.example.org`, `student01@…` to `student20@…`) and the class join code. The
answers are drawn with a fixed seed, so the class is the same on every run. It refuses to
run twice; reset with `docker compose down -v` (or delete the SQLite file) to seed again.

## Model benchmark (APX-02)

With `PUBLICAI_API_KEY` set, compare models on our tasks (see `llm.md`):

```bash
cd backend && uv run python -m app.bench.run --model <model id> --model <other id> --output bench.json
```

## Demo cache (DEMO-02)

To make the demo independent of the network, run the scenario once with
`LLM_CACHE_MODE=read_write`, then switch to `LLM_CACHE_MODE=read` for the
presentation. Identical requests (same sanitized messages, model and parameters)
are then served from the cache. See [`llm.md`](llm.md).

## Local development

The backend reads `.env` from `backend/` or from the repository root.

### Backend (`backend/`, Python 3.13, uv)

```bash
cd backend
uv sync                                              # create .venv and install
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API is served under `/api` (for example `/api/me`). `/health` is available
with and without the prefix. Interactive docs: <http://localhost:8000/docs>.

### Frontend (`frontend/`, Node ≥ 20.19)

```bash
cd frontend
npm ci
npm run dev        # http://localhost:5173, proxies /api to http://localhost:8000
```

Set `VITE_DEV_API_TARGET` to proxy to another backend URL.

> **npm 9 bug:** in the agent dev container, `npm install <pkg>` can crash with
> `Cannot read properties of null (reading 'edgesOut')`. Use `npx -y npm@10 install`.

## Checks and tests

| Where | Command |
|---|---|
| backend | `uv run ruff format`, `uv run ruff check`, `uv run mypy app`, `uv run pytest` |
| frontend | `npm run format`, `npm run lint`, `npm run typecheck`, `npm test`, `npm run build` |
| root | `docker compose config -q` |

Backend tests use an in-memory SQLite database and never call the network.
Frontend tests use Vitest, jsdom and Testing Library.
