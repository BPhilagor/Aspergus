# LLM: Models, Agents, Prompts and Privacy

> Code: `backend/app/llm/` (client, privacy, prompts, retrieval, structured
> outputs) and the services that use it (`backend/app/services/tutor.py`).

## Models

| Use | Setting | Default | Why |
|---|---|---|---|
| Tutor chat | `LLM_MODEL_CHAT` | `swiss-ai/apertus-v1.5-8b` | Latency matters in a conversation |
| Generation, diagnosis | `LLM_MODEL_GENERATION` | `swiss-ai/apertus-v1.5-70b` | Quality matters more than speed |

All models are served by the **Public AI Inference Utility**
(`PUBLICAI_BASE_URL`, OpenAI-compatible `POST /chat/completions`). Model IDs come
only from settings (D-08). The defaults are not measured yet (Q-05): the API key
has not been tested in the agent environment.

## The single client (`app/llm/client.py`)

Every call goes through `LLMClient.complete(messages, model, pseudonymizer, ...)`:

1. **Privacy layer:** every message is sanitized by the `Pseudonymizer` passed by
   the caller. The argument is mandatory, so the layer cannot be skipped.
2. **Cache (DEMO-02):** the key is the SHA-256 of the sanitized request (model,
   messages, temperature, max tokens). `LLM_CACHE_MODE` is `off`, `read` or
   `read_write`; files go to `LLM_CACHE_DIR`. Cached files contain only
   sanitized text.
3. **Retries (NFR-06):** timeouts, network errors, HTTP 429 and 5xx are retried
   `LLM_MAX_RETRIES` times with exponential backoff (`LLM_RETRY_BACKOFF_SECONDS`,
   doubled each try). Other HTTP errors fail at once. A final failure raises
   `ExternalServiceError`, returned as HTTP **503** `llm_unavailable`; the UI
   shows a translated message instead of crashing.
4. **Logging:** model ID, latency and cache hit, never the message content.
5. **Transparency (PRIV-03):** the result carries `sent_messages`, the exact
   sanitized messages, which the tutor UI shows under "What was sent to the model".

Tests replace the transport with `tests/llm/fakes.py`: the suite never calls the network.

### Structured outputs (`app/llm/structured.py`, GEN-03)

`complete_structured` asks for JSON, strips Markdown code fences and validates the
answer with a Pydantic schema. On failure, it sends the invalid answer and the
validation error back to the model and tries again, **at most twice**. It then
fails with HTTP 503 `llm_invalid_output`. It will be used by the generator (GEN).

## Privacy layer (`app/llm/privacy.py`, `app/services/privacy.py`)

- `class_pseudonymizer(db, class_id)` maps the class teacher to `Teacher` and each
  student to `Student_<id>`. Full names and each of their words (first names,
  last names) are replaced, case-insensitively, on word boundaries.
- Emails become `[email]` and phone numbers (international and Swiss formats)
  become `[phone]`. Ordinary numbers, such as math, are kept.
- Replies are re-identified (`Student_7` → real name) **only** for display in our UI
  (PRIV-02).
- Known limit: a name that the database does not know (for example, a friend
  mentioned in a question) is not detected.

## Prompts (`app/llm/prompts/`)

Markdown files with a front matter block (`version`, `purpose`). `load_prompt(name)`
parses them, and `Prompt.render(**values)` fills `{placeholders}` without
`str.format` (values may contain braces). `Prompt.label` (`name@version`) is
stored with every generated output, for the feedback dataset (FB-02).

| Prompt | Version | Used by |
|---|---|---|
| `tutor_system` | 1 | Tutor rules: never give the answer, Socratic steps, cite `[doc:x#y]`, reply in the student's language |
| `tutor_context` | 1 | Exercise, options, teacher hints, student status, course excerpts |

## Agents

### Tutor (`services/tutor.py`, TUT-01..04, TUT-06)

`POST /api/attempts/{id}/tutor`:

1. Rebuild the student's exact instance from the attempt seed.
2. **Retrieve** course excerpts with BM25 (see below). The query is the exercise
   prompt, the skill words, the teacher's hints and the question. Hints and skills
   are usually in the course language, which helps when the student asks in
   another language.
3. Build the messages: system rules (reply language = the student's preferred
   language), context, the last 8 messages, then the question.
4. **While the exercise is pending, the model never receives the solution or the
   explanation**, and every number in the reply equal to the numeric solution is
   replaced with `[…]` (TUT-02 guard). After the answer, the model receives the
   expected answer and the explanation, so it can explain the mistake.
5. Keep only citations of excerpts that were actually provided, store the
   question and the reply (with model ID and prompt version), and return the
   sources and the sanitized payload.

Temperature 0.4, at most 300 tokens per reply.

### Planned

Generator and verifier (GEN), diagnosis (STAT-03) and remediation (REM).

## Retrieval (`app/llm/retrieval.py`, D-09)

- Documents are split into chunks of about 200–1200 characters (paragraphs,
  long ones cut on sentences). Each chunk is cited as `doc:<document_id>#<index>`.
- Tokens are lower-cased and **accent-folded** (`dénominateur` = `denominateur`).
- Scoring uses **BM25Plus**. BM25Okapi gives zero or negative IDF on tiny corpora
  (one or two chunks, which is common for a single course sheet). Chunks sharing
  no token with the query are dropped, and the top 3 are kept.
- Known limit: retrieval is lexical. A question in German about a French course
  matches only through the exercise, skill and hint words.

## Known weaknesses of Apertus (APX-03)

To be measured with the benchmark (APX-02) once the API key works.
