# Apertus Learning

**An AI learning platform for Swiss schools, built entirely on public AI infrastructure.**
Teachers create exercise sessions, students solve them with a tutor that guides without
giving the answer away, and the app shows each teacher where the class is stuck, then
turns that into the next practice session. Every model call goes to
[Apertus](https://www.swiss-ai.org/apertus), the open Swiss model, through the Public AI
Inference Utility. Student names never leave the app.

Built for the **Swiss {ai} Weeks Lausanne Hackathon**, *Public AI* challenge:
*"What can you build on public AI infrastructure that you could (or would) never build on a
private API?"*

---

## Contents

1. [The idea](#1-the-idea)
2. [What it does](#2-what-it-does)
3. [Why it needs public AI: the added value](#3-why-it-needs-public-ai-the-added-value)
4. [How to run it](#4-how-to-run-it)
5. [How to use it](#5-how-to-use-it)
6. [How it is built](#6-how-it-is-built)
7. [Limits and next steps](#7-limits-and-next-steps)
8. [Documentation](#8-documentation)

---

## 1. The idea

Schools want AI help for their students and teachers, but they are stuck:

- **Children's data cannot go to a private AI provider** whose terms, prices and models can
  change overnight, and whose servers are outside Switzerland.
- **Generic chatbots give away answers.** A student who asks "what is 3/4 + 1/8?" gets the
  result, not the understanding.
- **Teachers lack time.** Writing exercises, correcting them and finding out who is stuck on
  what takes hours that could go to teaching.
- **Switzerland is multilingual.** A class can have students who read French, German or
  Italian better than the language of the course.

Apertus Learning answers these with an open Swiss model served as public infrastructure,
and puts code, not the model, in charge of anything that must be correct: answers, scores
and privacy.

## 2. What it does

### For teachers

| Feature | What happens |
|---|---|
| **Classes** | Create a class; students join with a code. |
| **Exercise sessions** | Write exercises with a simple form or JSON templates (random values, so each student gets their own numbers), import a `.json` file, or **generate them with Apertus**. |
| **Generation with Apertus** | Describe the learning objectives (optionally grounded in your uploaded course documents). Apertus writes the exercises; **our code computes and checks every solution** (20 random draws each), repairs what it can, and you approve each exercise before students see it. |
| **Course documents** | Upload PDF, Markdown or text. The tutor and the generator cite them by passage. |
| **Class dashboard** | Per session: mastery per skill, a student × skill heatmap, the weakest skills, frequent misconceptions and repeated wrong answers. |
| **AI summary of the class** | Apertus turns the statistics of the selected session into a short diagnosis: participation, main gaps with evidence, likely causes, a teaching suggestion and the students to help first. |
| **Practice session from the results** | One click: Apertus plans a practice session targeting the gaps (skills, objectives, difficulty, and why). A draft session opens with the generator filled in; you check it and generate. |
| **Feedback on AI output** | Rate generated exercises and tutor replies 👍/👎 with a comment; export the ratings as an anonymized open dataset to improve Apertus. |

### For students

| Feature | What happens |
|---|---|
| **Exercise player** | Numeric answers (`0.75` or `3/4`), multiple choice, short answers, and visual widgets (fraction bars, number line, function graph). Rounds, progress and a review of past answers. |
| **Socratic tutor** | Next to each exercise, the tutor gives progressive hints and asks questions. It does **not** give the final answer, and it cites the teacher's course passages. |
| **Own progress** | Mastery per skill and its evolution across rounds and reviews. |
| **Targeted review** | The student picks their weak skills: Apertus writes a short theory reminder grounded in the course, followed by practice exercises on exactly those skills. |
| **Course in their language** | If the student's language differs from the course's, the session, exercises and documents are translated by Apertus once and stored. |

### For everyone

- A **global assistant** on every page: it reads the page, answers questions, opens pages and
  fills forms that **the user checks and submits**.
- The UI in **French, German, Italian and English**.
- A **"What was sent to the model"** panel under every AI output, showing the exact
  pseudonymized payload.

## 3. Why it needs public AI: the added value

| | On a private API | Here |
|---|---|---|
| **Data sovereignty** | Pupils' answers leave the country, under terms that can change | Apertus runs on Swiss public compute (CSCS) through the Public AI Inference Utility |
| **Privacy by design** | Usually: trust the provider | Every request goes through one client that **pseudonymizes** students (`Student_12`) and removes emails and phone numbers; real names are restored only in our UI. The teacher can see exactly what was sent. |
| **Correctness** | The model's arithmetic is trusted | The model **never computes ground truth**: it writes solution expressions, and code (a sandboxed `simpleeval` engine, never `eval`) computes and verifies them. Scores and statistics are computed by code. |
| **Pedagogy** | Chatbots answer the question | The tutor guides; reviews and practice sessions target measured gaps. |
| **Teacher in control** | AI output goes straight to students | Generated exercises wait for approval; the assistant and the practice planner fill forms but never submit them in the teacher's place. |
| **Multilingual** | Often English-first | Apertus is multilingual: UI, tutor, generation and translation in FR, DE, IT (and EN). |
| **Giving back** | Feedback only improves the vendor's product | Teacher ratings are exported as an **open, anonymized dataset** for Apertus, and we document Apertus weaknesses we found. |
| **Reproducibility** | Model versions change silently | Model IDs live in configuration; every AI output records its model ID and prompt version. |

**The full loop, with the teacher in charge:**
*course documents → generated and verified exercises → students practise with a tutor →
statistics computed by code → AI diagnosis → AI-planned practice session → verified
exercises again.*

## 4. How to run it

### With Docker (recommended)

Requirements: Docker with Compose v2, and a Public AI API key
(<https://platform.publicai.co>).

```bash
cp .env.example .env          # then set PUBLICAI_API_KEY in .env
docker compose up --build
```

Open <http://localhost:8080>. Two containers start: `frontend` (nginx serving the React app
and proxying `/api`) and `backend` (FastAPI). Data (SQLite database and uploads) lives in
the `app-data` volume; reset everything with `docker compose down -v`.

**Demo data**, on an empty database: a teacher, 20 students, a fractions course, a published
session and 111 answers with clear gaps.

```bash
docker compose exec -e DEMO_PASSWORD=choose-one backend python -m app.demo.seed
```

It prints the logins (`teacher@demo.example.org`, `student01@…` to `student20@…`) and the
class join code.

**Offline demo:** run the scenario once with `LLM_CACHE_MODE=read_write`, then present with
`LLM_CACHE_MODE=read`: identical requests are served from the cache.

### Local development

```bash
# backend (Python 3.13, uv)
cd backend && uv sync
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000   # API docs: /docs

# frontend (Node ≥ 20.19)
cd frontend && npm ci
npm run dev                                                         # http://localhost:5173
```

### Configuration

Every setting is documented in [`.env.example`](.env.example). The main ones:

| Variable | Default | Role |
|---|---|---|
| `PUBLICAI_API_KEY` | (empty) | Public AI key (required for AI features) |
| `PUBLICAI_BASE_URL` | `https://api.publicai.co/v1` | Any OpenAI-compatible server works, including a local llama.cpp |
| `LLM_MODEL_GENERATION` | `swiss-ai/apertus-v1.5-70b` | Generation, diagnosis, practice plan |
| `LLM_MODEL_CHAT` | `swiss-ai/apertus-v1.5-8b` | Assistant and tutor replies (fast) |
| `LLM_MODEL_AGENT` | `swiss-ai/apertus-v1.5-70b` | Assistant planner (tools and actions as JSON) |
| `LLM_MODEL_TRANSLATION` | `swiss-ai/apertus-v1.5-70b` | Course translation |
| `LLM_CACHE_MODE` | `off` | `off`, `read` or `read_write` (demo cache) |

### Tests and checks

```bash
cd backend  && uv run ruff check && uv run mypy app && uv run pytest   # 267 tests, no network
cd frontend && npm run lint && npm run typecheck && npm test            # 132 tests
```

Unit tests mock the model; they never call the network.

## 5. How to use it

### A teacher's walkthrough

1. **Register** as a teacher, create a class and give the **join code** to the students.
2. **Create a session** in the class, then open its editor:
   - on the left, the **"Generate with Apertus"** tab: type the objectives (for example
     *"add fractions with different denominators, word problems about pizzas"*), pick the
     number, difficulty and types, and click **Generate**. Watch the progress; the report
     says what the verifier kept, repaired or rejected;
   - or the **"Add exercises"** tab: a simple form, or JSON templates with random values;
   - below, **upload course documents** with **Browse files…**;
   - on the right, the exercise list: **preview**, **edit**, **approve** generated
     exercises, rate them.
3. **Publish** the session.
4. Open the **dashboard** of the class and pick a session:
   - read the heatmap, weak skills and frequent mistakes;
   - click **Analyse the class** for the AI summary;
   - click **Create a practice session**: a draft opens with Apertus's reasoning and the
     generator filled in. Check it, click **Generate**, approve, publish.
5. Rate tutor replies on the dashboard; **export** the ratings as a dataset.

### A student's walkthrough

1. **Register** as a student and **join** the class with the code.
2. Open a session and **solve** the exercises. Stuck? Ask the **tutor** on the right: it
   hints and asks questions, citing the course.
3. See your **progress** per skill; pick weak skills and start a **review**: a short reminder,
   then targeted exercises.

At any time, the **assistant** (bottom right) can explain a page, open another one or fill
a form for you to check.

## 6. How it is built

```
Browser ──► frontend (nginx + React SPA) ──/api──► backend (FastAPI)
                                                     ├── SQLite + uploads (Docker volume)
                                                     └── single LLM client ──► Public AI API (Apertus)
                                                           ▲
                                            privacy layer: pseudonymize, then re-identify for the UI
```

| Layer | Stack |
|---|---|
| Backend | Python 3.13, FastAPI, SQLModel/SQLite, Pydantic, `uv`, `simpleeval`, BM25 retrieval (`rank-bm25`), argon2 passwords |
| Frontend | React, TypeScript (strict), Vite, Tailwind CSS, i18next, Vitest + Testing Library |
| Ops | Docker Compose, two non-root containers with healthchecks, named volume |

### The agents

| Agent | Model | What it does | What code guarantees |
|---|---|---|---|
| **Generator** | 70B | Writes exercise templates as JSON from objectives and course passages | Schema validation with error feedback (≤ 2 retries); a verifier draws 20 samples per exercise and checks the solution, typable answers, distinct choices, no answer leak; one repair round; teacher approval |
| **Tutor / assistant** | 8B replies, 70B planner | Plans with read-only tools (read the page, search the course), then streams a Socratic reply with citations, or navigates and fills forms | The planner's actions are checked; forms are filled, never submitted for the user; an answer-leak guard |
| **Diagnosis** | 70B | Summarizes the class gaps of the selected session | All numbers computed by code; participation and per-student results given explicitly so a few students are not read as the class |
| **Practice planner** | 70B | Plans a session targeting the gaps | Only skills of the class (near-miss tags mapped); no student named in the session texts; draft only |
| **Remediation** | 70B | Writes a theory reminder for the student's weak skills | Exercises are copied from validated class exercises; attempts update mastery |
| **Translator** | 70B | Translates course content into the student's language | Placeholders such as `{a}` must be kept, checked by code; stored once |

More: [`docs/architecture.md`](docs/architecture.md) and [`docs/llm.md`](docs/llm.md).

### Engineering choices

- **One LLM client** for every call: timeouts, retries, logging of model ID and latency, the
  privacy layer and the demo cache, in one place.
- **Versioned prompts** in `backend/app/llm/prompts/`; each output records `name@version`.
- **Structured outputs** validated by Pydantic, errors fed back to the model.
- **Decisions are logged** with their rationale in [`docs/decisions.md`](docs/decisions.md)
  (69 so far), and requirements are tracked with IDs in
  [`docs/specification.md`](docs/specification.md).

## 7. Limits and next steps

- **Not production-hardened:** no password reset, school SSO or multi-school administration.
- **Privacy layer:** it replaces the names the database knows; a name it does not know (a
  friend mentioned in a question) is not detected.
- **Retrieval is lexical** (BM25): a German question about a French course matches less well.
- **Apertus weaknesses we met** (documented in [`docs/llm.md`](docs/llm.md)): it can
  "correct" the spelling of a teacher's skill tag, and keeps naming a student in text meant
  for the whole class even after feedback. Both are now repaired by code.
- **Next:** a digest of tutor conversations ("what are my students stuck on?"), a review of
  hand-written exercises by Apertus, progress messages to families in their own language,
  and lesson plans from course documents.

## 8. Documentation

Everything is in [`docs/`](docs/README.md):

| File | Content |
|---|---|
| [`specification.md`](docs/specification.md) | Requirements with IDs, priorities and status |
| [`setup.md`](docs/setup.md) | Running, configuration, local models, demo data, tests |
| [`architecture.md`](docs/architecture.md) | Structure, components, data flow, agent pipeline |
| [`llm.md`](docs/llm.md) | Models, prompts, agents, privacy layer, known weaknesses |
| [`api.md`](docs/api.md) | Every endpoint |
| [`data-model.md`](docs/data-model.md) | Tables and relations |
| [`exercise-format.md`](docs/exercise-format.md) | Exercise template format with examples |
| [`decisions.md`](docs/decisions.md) | Decision log |
| [`changelog.md`](docs/changelog.md) | Notable changes |
