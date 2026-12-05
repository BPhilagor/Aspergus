# LLM: Models, Agents, Prompts and Privacy

> Code: `backend/app/llm/` (client, privacy, prompts, retrieval, structured
> outputs) and the services that use it (`backend/app/services/assistant.py`, `tutor.py`,
> `generator.py`...).

## Models

| Use | Setting | Default | Why |
|---|---|---|---|
| Assistant reply (and tutor) | `LLM_MODEL_CHAT` | `swiss-ai/apertus-v1.5-8b` | Latency matters in a conversation |
| Assistant planner | `LLM_MODEL_AGENT` | `swiss-ai/apertus-v1.5-70b` | Reliable JSON plans; short outputs keep it under 1.5 s |
| Generation, diagnosis | `LLM_MODEL_GENERATION` | `swiss-ai/apertus-v1.5-70b` | Quality matters more than speed |
| Course translation | `LLM_MODEL_TRANSLATION` | `swiss-ai/apertus-v1.5-70b` | Done once per text and language, then stored; quality first |

All models are served by the **Public AI Inference Utility**
(`PUBLICAI_BASE_URL`, OpenAI-compatible `POST /chat/completions`). Model IDs come
only from settings (D-08). Measured with the Public AI key on 2026-12-05: see the
assistant section below.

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
| `assistant_planner` | 10 | Planner of the assistant: tools, actions (navigate, fill, submit), start/review rules with examples, pages and shared forms of the role; JSON only |
| `assistant_system` | 4 | Assistant reply: never give an exercise answer, answer from the data given, never say it cannot act, report actions in the past tense, cite `[doc:x#y]`, light Markdown, reply in the detected language |
| `assistant_context` | 2 | Context of both calls: current page data, data read by tools, actions run, page opened, excerpts |
| `assistant_done` | 2 | Note after the user's message when actions ran: report them in the reply language, never say it cannot act |
| `tutor_exercise` | 1 | Exercise section on the player: Socratic tutor rules (under 80 words, progressive hints) |
| `tutor_context` | 1 | Exercise, options, teacher hints, student status, course excerpts |
| `diagnosis_system` | 2 | Diagnosis rules: only the given numbers; participation first, no judgment of the class from a few students; mastery vs success rate; gaps with evidence, likely causes, one teaching suggestion, students to help; teacher's language, < 150 words |
| `diagnosis_context` | 2 | Participation (who answered, who has not), class skills with the number of students behind each, weak skills, misconceptions, repeated wrong answers, every answering student's results per skill and untried skills |
| `practice_plan` | 1 | Practice planner: JSON plan (title, objectives, skills from the class list, difficulty, rationale) from the diagnosis context; weakest skills first, consolidation when there is no gap, no student name in title or objectives |
| `remediation_system` | 1 | Reminder rules: rule + worked example per skill, explain typical mistakes, cite excerpts, student's language, < 180 words |
| `remediation_context` | 1 | Skills, the student's misconceptions, example prompts and hints of the practice exercises, course excerpts |
| `generator_system` | 2 | Generator rules and the format reference (`exercise_format_reference.txt`, a raw asset inserted with `load_prompt_asset`, so its JSON braces are not placeholders) |
| `generator_request` | 1 | Objectives, skill tags, count, types, language, difficulty, course excerpts |
| `generator_repair` | 1 | Rejected templates with the verifier's issues |

## Agents

### Global assistant (`services/assistant.py`, AST-01..06, TUT-01..06, D-60..D-62)

One assistant, on every page after login, replaces the per-page tutor box. A user has a
current conversation (`assistantconversation`); "New conversation" starts another one and
keeps the old messages. Each message (`POST /api/assistant/stream`) carries the page path,
the attempt shown by the player (if any) and the **shared forms** of the user's role
(catalog in `frontend/src/features/assistant/formCatalog.ts`; forms on the page carry their
current values).

1. **Context, built by code.** `read_page(path)` (`services/assistant_pages.py`) returns the
   data the user sees on the current page, through the regular services, so the access
   rules apply and student views never contain solutions. On the player, the **tutor rules**
   apply: `services/tutor.py` rebuilds the exercise, without solution or explanation while it
   is pending (TUT-06), and retrieves course excerpts (BM25) for the question. On another
   session page, excerpts of that session's course are retrieved for the message.
2. **Planner** (`assistant_planner` prompt, `LLM_MODEL_AGENT`, default Apertus 70B,
   temperature 0.1). It answers JSON validated against `AgentStep` (with the usual two
   validation retries): either a **read-only tool** — `read_page(path)` or
   `search_course(session_id, query)` — or the final list of **actions**: `navigate(path)`
   (one at most) and `fill_form(form, values)`. Tool results are fed back; at most 3 tool
   calls, never the same call twice. An invalid plan means no action, not an error.
3. **Action check** (`services/assistant_actions.py`): paths must be known pages
   (`services/site_map.py`, mirror of the frontend routes); a fill keeps only the fields of
   a form that was sent, with values coerced to the field kind (numbers clamped, options
   matched, texts truncated). Pseudonyms in values are re-identified. The checked actions are
   sent as an `actions` event **before** the reply, so the page changes while it is written.
4. **Reply** (`assistant_system` + `assistant_context` prompts, `LLM_MODEL_CHAT`, Apertus 8B,
   temperature 0.4, ≤ 400 tokens) is streamed with the same safe cutting as before (D-48):
   names restored and, next to a pending exercise, numbers equal to the solution replaced
   with `[…]`. Only citations of excerpts actually given are kept.
5. The message and the reply are stored (`assistantmessage`, with page, attempt, actions,
   citations, model and prompt version). Replies written next to an exercise are the
   "tutor replies" teachers rate (FB-01).

**After the actions** (D-63), the reply context lists the actions in words ("Opened this page
for the user…", "Prefilled the form…") and, after a navigation, the data of the page the user
is now on. The reply language is detected from the message (`app/llm/language.py`), falling
back to the user's preferred language. Replies may use a small Markdown subset, rendered
safely by the frontend (`lib/markdown.ts`).

**The user submits forms** (D-61), with one exception (D-64): the browser puts the values
in the form, marks the fields it filled, and the user checks, corrects and submits. Forms
marked `submittable` in the catalog (only "review my gaps", which creates a review private
to the student) may be submitted by the assistant when the student asks to start a review.
The assistant never fills the answer of an exercise (planner rule, and the answer form is
not shared).

**Reviews** (D-64). Every student session listed on the classes, class and session pages
carries `skills_to_review` and, when a review is unfinished, `open_review_player_path`.
The planner starts a review (navigate to the session page, fill and submit "review my
gaps") or resumes the open one. Code guards make this reliable:
- a navigation is moved to the page of a form filled after it (the player is replaced by
  the session page when "review my gaps" must be filled there);
- a review request (`révis`, `revoir`, `review`, `wiederhol`, `ripass`, `ripet`) on a
  session with an unfinished review always opens that review
  (`services/assistant_review.py`);
- a navigation to a page the user may not see is dropped;
- multiselect values are matched to options leniently ("fraction" selects every skill
  containing it).

The reply model gets the actions in words twice: in the context, and in a note appended to
the user's message (`assistant_done.md`), which stops the 8B model from saying it cannot
act.

**Privacy.** Every planner and reply call goes through the pseudonymizer of all the user's
classes (`user_pseudonymizer`). `sent_to_model` in the final event lists the messages of
the last planner call and of the reply (PRIV-03).

**Measured with Apertus (2026-12-05).** Planner call 0.7–1.5 s (70B), reply first token
0.3–0.6 s (8B); a message with one tool call and actions takes 6–8 s in total.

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
puts them into words for the teacher, in the teacher's language. The scope is the session
shown on the dashboard (D-67). The context starts with participation, written as a sentence
("1 student(s) out of 21") so a pseudonym such as `Student_2` is not read as a count; absent
students are named up to 8, then only counted. Every student who answered gets a line with
their level, mastery and correct/attempts per skill. Student names go through
the class pseudonymizer and are restored in the summary. Without answers, no call is made
(`422`). The summary is not stored: the teacher asks again when the data changes.

### Practice plan (`services/practice.py`, STAT-05)

`POST /api/classes/{id}/practice-sessions`, model `LLM_MODEL_GENERATION`, temperature 0.3,
at most 600 tokens. Same context as the diagnosis (D-67 scope). The plan is a structured
output checked by code (D-68):
- **Skills** must be skills of the class results. A near-miss tag (similarity ≥ 0.8, for
  example `culinaire` for the teacher's `culineaire`) is mapped to the class tag; any other
  unknown tag is fed back to the model (at most 2 retries).
- **No student in the title or objectives**, which reach the exercises: sentences of the
  objectives naming a pseudonym are dropped; a title naming one is fed back. The rationale,
  for the teacher only, may name students; names are restored in it.
- A **draft** session is created with the plan's title, in the source session's language.
  The editor opens with the plan explained and the generator filled in; the teacher starts
  the generation, so exercises still go through the verifier and the approval step.

Measured on the dev data: the fraction session (21 students) gives a plan on
`fractions.addition_different_denominators` (mastery 37 %, misconception `adds_denominators`,
difficulty 2); "Patate" (1 of 21 students) gives a consolidation plan whose rationale says
the data rests on one student. Apertus corrected the misspelled tag and named the student
in the objectives at every try: both are now repaired by code (weakness for APX-03).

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
 "prompt_version": "assistant_system@2", "input": {"exercise": "...", "question": "..."},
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

## Course translation (TRL-01, D-66)

A student whose language differs from the course's reads it translated. The browser first
reads the status (`GET /sessions/{id}/translation`, no model); when texts are missing it
calls `POST`, and shows "Apertus is translating this course" with the reason for the wait.
- **What:** session title and description, and per exercise the prompt, explanation, hints
  and option texts (`template_texts`). Short-text accepted answers are grading data and are
  not translated, so a translated short-text exercise is still graded on the original
  answers. Documents are translated chunk by chunk when the student opens the reader.
- **How:** prompt `translation` (v1), one call per exercise or chunk, up to 4 in parallel,
  temperature 0.1, through the class pseudonymizer. The output schema checks the number of
  texts and that every `{placeholder}` is kept; a failure is fed back (two retries), then
  the source keeps its original text and `failed` counts it.
- **Storage:** table `translation`, keyed by a hash of the source texts and the target
  language, so the review copies of an exercise reuse its translation. Serving reads it
  with no model call (`services/translation_store.py`): values, solutions and grading are
  those of the original template.
- **Measured:** the demo fraction session (title and 6 exercises) in 4.5 s, its 5-chunk
  document in 4.6 s, then 16 ms.

