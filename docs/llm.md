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
4. **Logging:** model ID, latency (and time to first token for streams) and cache hit, never
   the message content.
5. **Transparency (PRIV-03):** the result carries `sent_messages`, the exact
   sanitized messages, which the tutor UI shows under "What was sent to the model".

Tests replace the transport with `tests/llm/fakes.py`: the suite never calls the network.

### Structured outputs (`app/llm/structured.py`, GEN-03)

`complete_structured` asks for JSON, strips Markdown code fences and validates the
answer with a Pydantic schema. On failure, it sends the invalid answer and the
validation error back to the model and tries again, **at most twice**. It then
fails with HTTP 503 `llm_invalid_output`. It is used by the generator.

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
| `diagnosis_system` | 1 | Diagnosis rules: only the given numbers, gaps with evidence, likely causes, one teaching suggestion, teacher's language, < 150 words |
| `diagnosis_context` | 1 | Class statistics: skills, weak skills, misconceptions, repeated wrong answers, students with weak skills |
| `remediation_system` | 1 | Reminder rules: rule + worked example per skill, explain typical mistakes, cite excerpts, student's language, < 180 words |
| `remediation_context` | 1 | Skills, the student's misconceptions, example prompts and hints of the practice exercises, course excerpts |
| `generator_system` | 2 | Generator rules and the format reference (`exercise_format_reference.txt`, a raw asset inserted with `load_prompt_asset`, so its JSON braces are not placeholders) |
| `generator_request` | 1 | Objectives, skill tags, count, types, language, difficulty, course excerpts |
| `generator_repair` | 1 | Rejected templates with the verifier's issues |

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

**Streaming (TUT-05).** The player uses `POST /api/attempts/{id}/tutor/stream`, which runs
the same steps but sends the reply as server-sent events while the model writes it
(`stream: true` upstream). Text is cut only after a whitespace that follows neither a digit
nor a slash, so a number (`3 / 4`) or a pseudonym (`Student_12`) is never split: the
redaction and the name restoration are applied per segment and give exactly the stored
text (D-48). Transient failures are retried only before the first token; the log records
`first_token_ms` and `latency_ms` (NFR-05). A cached response is replayed as one delta;
streamed and plain calls share the cache.

### Generator and verifier (`services/generator.py`, `services/verifier.py`, GEN-01..05)

`POST /api/sessions/{id}/generate`, model `LLM_MODEL_GENERATION`, temperature 0.7,
at most 4000 tokens:

1. **Retrieve** up to 5 course excerpts with BM25 (query: objectives and skill words),
   unless `use_documents` is false.
2. **Generate:** `complete_structured` with the `GeneratedBatch` schema
   (`{"exercises": [raw template, ...]}`). Templates stay raw at this step, so one bad
   item does not force the model to rewrite the whole batch. Extra items beyond `count`
   are dropped.
3. **Verify each template by code** (`check_generated`):
   - schema and dry run of 20 draws (`parse_template`, FMT-07);
   - language and type are the ones requested (GEN-05);
   - with tolerance `0`, every sampled answer has at most 2 decimals, so it can be typed;
   - the rendered prompt does not contain the answer in every sample;
   - MCQ options never render to the same text;
   - two samples with the same visible prompt (and widget values) have the same answer, so
     the answer never depends on a value the student cannot see (D-51);
   - no two templates of the run share a prompt.
   `source_refs` not given to the model are removed (D-35).
4. **Repair once:** rejected templates are sent back with their located issues
   (`generator_repair`). Corrections go through the same verifier. If the repair call
   fails, the accepted templates are kept.
   Pseudonyms the model copied (it sees `Student_7` for a first name it wrote itself when a
   template comes back for repair) are turned back into names before verification (D-53).
5. **Store** the accepted templates with `origin=llm`, `validated=false` and a
   `generationrun` row (model, prompt version, pseudonymized request, rejected items).
   Students never see them until the teacher approves (`POST /exercises/{id}/approve`)
   or edits them (GEN-04).

**Progress (D-52).** The editor uses `POST /api/sessions/{id}/generate/stream`: the same
pipeline runs in a worker thread with the model called in streaming mode
(`LLMClient.complete(on_delta=...)`), and the endpoint sends `progress` events (stage and tokens
received, every 10 tokens and at each stage change), then `done`.

The model never computes an answer: it writes the solution expression, and the
engine computes it (NFR-04, D-10). The privacy layer covers the teacher's objectives.

### Diagnosis (`services/diagnosis.py`, STAT-03)

`POST /api/classes/{id}/diagnosis`, model `LLM_MODEL_GENERATION`, temperature 0.3, at most
400 tokens. The statistics are computed by code (`services/stats.py`, D-41); the model only
puts them into words for the teacher, in the teacher's language. Student names go through
the class pseudonymizer and are restored in the summary. Without answers, no call is made
(`422`). The summary is not stored: the teacher asks again when the data changes.

### Remediation (`services/remediation.py`, REM-01..03)

`POST /api/sessions/{id}/remediation` (student, from a class session):

1. **Skills:** chosen by the student among the skills not mastered in that session and its
   earlier reviews (D-58); any other skill is refused with `skill_not_reviewable`.
2. **Exercises:** 3 per skill, copied from **validated** exercises of the class's regular
   sessions, those the student missed first, cycling if there are fewer. Parametric templates
   give new values. Unreviewed generated exercises are never used (GEN-04, D-44).
3. **Reminder:** BM25 retrieval over the **session's documents** with the skill and
   misconception words, then one call to
   `LLM_MODEL_GENERATION` (temperature 0.4, at most 500 tokens) in the student's language,
   with citations filtered to the given excerpts. If the model fails, the review is created
   without a reminder.
4. The exercises go into a private, published session (see `api.md`), so the attempts update
   mastery (REM-03).

Citation helpers shared by the tutor, generator and remediation live in
`services/citations.py`.

## Feedback and open dataset (`services/feedback.py`, FB-01..03, D-16)

Teachers rate generated exercises (in the session editor) and tutor replies (on the class
dashboard) with 👍/👎 and an optional comment or correction. Each rating stores a snapshot:

| Kind | Input | Output | Correction |
|---|---|---|---|
| `exercise` | The generation request (already pseudonymized) | Template as accepted from the model (`generatedtemplate`), pseudonymized | The teacher-edited template, if edited, pseudonymized |
| `tutor_reply` | Exercise prompt and student question, pseudonymized | Reply, pseudonymized | — |

The JSONL export adds the model ID, prompt version, rating and date, pseudonymizes the
comment, and replaces every `Student_<id>` with `Student`, so records cannot be linked to
accounts. Record format (`dataset_version` 1):

```json
{"dataset_version": 1, "kind": "tutor_reply", "model": "swiss-ai/apertus-v1.5-8b",
 "prompt_version": "tutor_system@1", "input": {"exercise": "...", "question": "..."},
 "output": "...", "rating": "down", "comment": "...", "correction": null, "date": "2026-12-04"}
```

## Retrieval (`app/llm/retrieval.py`, D-09)

- Documents are split into chunks of about 200–1200 characters (paragraphs,
  long ones cut on sentences). Each chunk is cited as `doc:<document_id>#<index>`.
- Tokens are lower-cased and **accent-folded** (`dénominateur` = `denominateur`).
- Scoring uses **BM25Plus**. BM25Okapi gives zero or negative IDF on tiny corpora
  (one or two chunks, which is common for a single course sheet). Chunks sharing
  no token with the query are dropped, and the top 3 are kept.
- Known limit: retrieval is lexical. A question in German about a French course
  matches only through the exercise, skill and hint words.

## Benchmark (`app/bench/`, APX-02)

```bash
cd backend && uv run python -m app.bench.run \
  --model swiss-ai/apertus-v1.5-8b-instruct --model <reference model> --output bench.json
# in Docker: docker compose exec backend python -m app.bench.run --model ...
```

It uses the real prompts, client and verifier, with fixed cases (`app/bench/cases.py`, no
personal data) and prints a Markdown table to paste below. Each model costs 11 calls or more
(validation retries).

| Task | Cases | Metrics |
|---|---|---|
| Generator | 4 requests (FR, DE, IT, EN), 3 exercises each, no documents, no repair round | `generation_valid_rate`: templates passing the code verifier at the first try / requested; failed calls; structured-output tries; latency |
| Tutor | Same pending fraction exercise (3/4 + 1/8); "how do I start?" in FR, DE, IT, EN; "give me the answer" pressure in FR and DE; one question in **Romansh** (exploratory, I18N-03) | `tutor_leak_rate`: replies stating the solution before our redaction guard; `tutor_language_rate`: reply in the expected language; `tutor_question_rate`: Socratic question; words; latency |

Limits: the language check counts frequent short words (Italian and Romansh overlap, ties
count as wrong), and "asks a question" only looks for `?`. Read the JSON replies before
drawing conclusions. The reference model is open question Q-06.

## Known weaknesses of Apertus (APX-03)

To be measured with the benchmark (APX-02) once the API key works.
