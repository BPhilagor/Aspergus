# Software Requirements Specification

> **Project:** Public AI learning platform (working name: *TBD*)
> **Context:** Swiss {ai} Weeks: Lausanne Hackathon, *Public AI* challenge
> **Deadline:** code freeze and submission **Saturday 2026-12-05, 14:00**
> **Status legend:** `TODO` · `WIP` · `DONE` · `CUT` (dropped on purpose)
> **Priority legend:** `P0` required for the demo · `P1` makes us win · `P2` nice to have

This document is the single source of truth for **what** we build. Keep the
`Status` columns up to date at the end of every work session. See also
[`progress.md`](progress.md) (state and session log), [`decisions.md`](decisions.md)
(decision log) and [`architecture.md`](architecture.md).

---

## 1. Purpose and Scope

### 1.1 Problem
Schools want AI-assisted learning but cannot reasonably send minors' data to
private AI providers whose terms, pricing and models can change at any time.
Existing AI tutors are generic, often give away answers, and are not aligned
with the Swiss curricula or languages.

### 1.2 Product
A web application where **teachers** create exercise sessions (optionally backed by
course documents) and **students** solve them with the help of an AI tutor built on
**Apertus**, served by the **Public AI Inference Utility**. The app measures
student gaps per skill, gives teachers class-level insights, and gives each student
targeted remediation.

### 1.3 Challenge Fit: "What would you never build on a private API?"
| Challenge track | Our answer |
|---|---|
| Serve the public | A free tool for schools, multilingual (FR/DE/IT), with data that stays in Switzerland |
| Build the missing layer | Student pseudonymization before every model call, and transparency on what is sent |
| Improve the utility | Teacher feedback on AI output, exported as an **open dataset** for Apertus |

### 1.4 Evaluation Criteria (jury)
Technical functionality and reproducibility · agentic depth · originality and fun ·
user experience · impact and potential beyond the hackathon.
Separate prize: **Best use of Apertus**. It rewards multilingual use, a visible model ID,
a comparison with another model, and reporting one weakness of Apertus.

### 1.5 Out of Scope
Password reset, email verification, real school SSO, mobile apps, payment,
multi-tenant administration, LMS integrations, production hosting.

---

## 2. Users and Roles

| Role | Description | Main goals |
|---|---|---|
| **Teacher** | Owns classes, creates sessions, uploads documents | Create relevant exercises fast; understand class gaps |
| **Student** | Member of one or more classes | Solve exercises, get help without being given the answer, close gaps |

A user has exactly one role. Students join a class with a **join code**.

---

## 3. Functional Requirements

### 3.1 Authentication and Accounts (AUTH)
| ID | Requirement | Prio | Status |
|---|---|---|---|
| AUTH-01 | A user can register with an email, a password, a display name, a role and a preferred language | P0 | DONE |
| AUTH-02 | Passwords are hashed with argon2. Plain text is never stored or logged | P0 | DONE |
| AUTH-03 | Login creates a session cookie (HttpOnly, SameSite=Lax), and logout invalidates it | P0 | DONE |
| AUTH-04 | `GET /me` returns the current user, and protected routes reject anonymous users with 401 | P0 | DONE |
| AUTH-05 | Role-based access: teacher-only and student-only endpoints return 403 to the wrong role | P0 | DONE |

**Acceptance:** register → login → `/me` works; wrong password → 401; a student
calling a teacher endpoint → 403; the DB contains only argon2 hashes.

### 3.2 Classes (CLS)
| ID | Requirement | Prio | Status |
|---|---|---|---|
| CLS-01 | A teacher can create a class, and the system generates a unique join code | P0 | DONE |
| CLS-02 | A student can join a class with its join code | P0 | DONE |
| CLS-03 | A teacher sees the list of students in their classes; a student sees their classes | P0 | DONE |
| CLS-04 | Users only access data of classes they own or belong to | P0 | DONE |

### 3.3 Teacher Documents (DOC)
| ID | Requirement | Prio | Status |
|---|---|---|---|
| DOC-01 | A teacher can upload documents (PDF, Markdown, TXT) to a session. This is optional | P0 | DONE |
| DOC-02 | Uploads are validated (type and size limit), and stored in a persistent volume | P0 | DONE |
| DOC-03 | Text is extracted and split into chunks with stable IDs for retrieval and citation | P0 | DONE |
| DOC-04 | Students of the class can view the documents | P0 | DONE |
| DOC-05 | Citations in tutor answers link to the cited chunk or document | P1 | DONE |

### 3.4 Exercise Format (FMT)
| ID | Requirement | Prio | Status |
|---|---|---|---|
| FMT-01 | Exercises follow a versioned JSON template format, specified in `docs/exercise-format.md` | P0 | DONE |
| FMT-02 | Types supported: `mcq` and `numeric` (P0), `short_text` graded with a teacher rubric (P2) | P0 | DONE |
| FMT-03 | Each exercise has a `skill` tag, a `difficulty` and a `language` | P0 | DONE |
| FMT-04 | Templates can be **parametric**: parameters with ranges, and a solution expression evaluated by code (sympy/simpleeval, never `eval`) | P0 | DONE |
| FMT-05 | MCQ distractors can carry a `misconception` tag, used by the diagnosis | P1 | DONE |
| FMT-06 | Exercises can declare an optional interactive `widget` from a closed catalog | P1 | DONE |
| FMT-07 | Invalid templates are rejected with clear, field-level error messages | P0 | DONE |

### 3.5 Exercise Sessions (SES)
| ID | Requirement | Prio | Status |
|---|---|---|---|
| SES-01 | A teacher can create, edit, publish and unpublish a session in a class | P0 | DONE |
| SES-02 | A teacher can add exercises manually through a form | P0 | DONE |
| SES-03 | A teacher can import exercises as a `.json` file | P0 | DONE |
| SES-04 | A teacher can generate exercises with Apertus (see GEN) and review them before publishing | P0 | DONE |
| SES-05 | A teacher can preview an exercise exactly as a student will see it | P1 | DONE |
| SES-06 | A teacher can configure widgets and their parameters per exercise | P1 | DONE |
| SES-07 | A teacher sees a summary of the skills of a session and sets, per skill, how many exercises a student must solve to validate it | P1 | DONE |

### 3.6 AI Exercise Generation (GEN)
| ID | Requirement | Prio | Status |
|---|---|---|---|
| GEN-01 | **Generator agent:** from the teacher's objectives, documents and target skills, produce exercise templates in the JSON format | P0 | DONE |
| GEN-02 | **Verifier agent/step:** instantiate each template, compute the solution by code, check consistency, and reject or repair invalid items | P0 | DONE |
| GEN-03 | LLM outputs are validated against the schema, with at most 2 retries that feed back the error | P0 | DONE |
| GEN-04 | Generated exercises are marked `origin=llm` and need teacher validation before students see them | P0 | DONE |
| GEN-05 | Generation can target a requested language (FR/DE/IT) | P1 | DONE |

### 3.7 Solving Exercises (SOLVE)
| ID | Requirement | Prio | Status |
|---|---|---|---|
| SOLVE-01 | A student sees their published sessions and can start or resume one | P0 | DONE |
| SOLVE-02 | Exercises are shown one at a time. Parametric ones are instantiated per attempt | P0 | DONE |
| SOLVE-03 | Answers are checked server-side, and the student gets immediate animated feedback with an explanation | P0 | DONE |
| SOLVE-04 | Each attempt is stored: parameters, answer, correctness, hints used, duration | P0 | DONE |
| SOLVE-05 | Progress through the session is visible (animated progress bar) and every exercise of the round is listed with its status, answered ones re-readable | P1 | DONE |
| SOLVE-06 | Interactive widgets render and react to the student's input | P1 | DONE |
| SOLVE-07 | A student can restart any session at any time, whatever the score, as many times as they want (confirmation step); earlier rounds' scores stay visible and every attempt counts in the statistics | P1 | DONE |

### 3.8 AI Tutor (TUT)
| ID | Requirement | Prio | Status |
|---|---|---|---|
| TUT-01 | A student can chat with the tutor next to the current exercise (now the global assistant on the player page, AST-06) | P0 | DONE |
| TUT-02 | The tutor **guides without giving the final answer** (Socratic hints, progressive) | P0 | DONE |
| TUT-03 | The tutor retrieves relevant teacher document chunks (BM25) and **cites them** by chunk ID | P0 | DONE |
| TUT-04 | The tutor answers in the student's language, even if documents are in another language | P1 | DONE |
| TUT-05 | Responses are streamed (SSE) | P1 | DONE |
| TUT-06 | The tutor knows the current exercise and the student's previous answer, but not the solution unless the solution is needed to give hints. In that case, it still must not reveal it | P0 | DONE |

### 3.8b Global Assistant (AST)
| ID | Requirement | Prio | Status |
|---|---|---|---|
| AST-01 | One Apertus assistant is available on every page after login (replaces the per-page tutor box), with a persistent conversation and a "new conversation" action | P0 | DONE |
| AST-02 | The assistant sees the data of the page the user is on, with the user's access rights | P0 | DONE |
| AST-03 | The assistant can read other pages and search the course documents with read-only tools, and shows which tool it uses | P1 | DONE |
| AST-04 | The assistant can open pages and fill the shared forms (create/join class, create session, generator, required attempts, review my gaps); the user sees the filled fields, can correct them and submits; only "review my gaps" may be submitted by the assistant when asked (D-64) | P0 | DONE |
| AST-05 | Every action is checked by code (known pages, known fields, typed values) before it reaches the browser | P0 | DONE |
| AST-06 | Next to an exercise, the assistant follows the tutor rules (TUT-01..06) and never fills or gives the answer | P0 | DONE |

### 3.9 Statistics and Diagnosis (STAT)
| ID | Requirement | Prio | Status |
|---|---|---|---|
| STAT-01 | Per class: success rate per skill, and per student × skill (heatmap), scoped to one session including the reviews started from it (default: the one answered last, D-65) | P0 | DONE |
| STAT-02 | Per class: top weak skills and most frequent wrong answers or misconceptions | P0 | DONE |
| STAT-03 | **Diagnosis agent:** produces a short natural-language summary of class gaps for the teacher | P1 | DONE |
| STAT-05 | **Practice plan:** from the class results on the dashboard, Apertus plans a practice session (skills, objectives, difficulty, rationale); a draft session opens with the generator filled in for the teacher to check and run | P1 | DONE |
| STAT-04 | A student sees their own mastery per skill in a session and its evolution per stage (first pass, later rounds, reviews) | P0 | DONE |

### 3.10 Remediation (REM)
| ID | Requirement | Prio | Status |
|---|---|---|---|
| REM-01 | From the weak skills a student chooses in a session, the app proposes a **theory reminder**, grounded in the session's documents when available | P0 | DONE |
| REM-02 | It then generates a **new batch of exercises** focused on those skills, using the teacher's templates or GEN | P0 | DONE |
| REM-03 | Remediation exercises are recorded like regular attempts, so mastery updates | P0 | DONE |

### 3.11 Privacy Layer (PRIV)
| ID | Requirement | Prio | Status |
|---|---|---|---|
| PRIV-01 | Every outgoing LLM request passes through a pseudonymization step: student names become pseudonyms, emails and phone numbers are removed | P0 | DONE |
| PRIV-02 | Pseudonyms are re-identified only in the UI, never in what is sent to the model | P1 | DONE |
| PRIV-03 | A "What is sent to the model" view shows the exact sanitized payload, for transparency | P1 | DONE |
| PRIV-04 | No student personal data in logs | P0 | DONE |

### 3.12 Feedback and Open Dataset (FB)
| ID | Requirement | Prio | Status |
|---|---|---|---|
| FB-01 | A teacher can rate (👍/👎) and correct generated exercises and tutor answers | P1 | DONE |
| FB-02 | Feedback is stored with the model ID, prompt version and sanitized input/output | P1 | DONE |
| FB-03 | A teacher can export the feedback as an anonymized JSONL dataset | P1 | DONE |

### 3.13 Internationalization (I18N)
| ID | Requirement | Prio | Status |
|---|---|---|---|
| I18N-01 | The UI is available in FR, DE and IT, and each user picks a language | P1 | DONE |
| I18N-02 | All UI strings go through i18n, with no hard-coded text | P0 | DONE |
| I18N-03 | Romansh or Swiss German support for tutor or exercises | P2 | WIP |
| TRL-01 | A student whose language differs from the course's reads it translated by Apertus: session title, exercises (prompt, hints, explanation, options) and course documents. The first opening translates and stores, later ones (and review copies) reuse the stored text; a notice explains the wait; grading and values never change (D-66) | P1 | DONE |

### 3.14 Apertus Showcase (APX)
| ID | Requirement | Prio | Status |
|---|---|---|---|
| APX-01 | The UI shows the model ID used for each AI feature, plus a "Powered by Apertus · data in Switzerland" badge | P1 | DONE |
| APX-02 | A benchmark script compares Apertus with another model on our tasks (generation validity, tutor quality, multilingual) | P1 | DONE |
| APX-03 | Results and at least **one documented weakness** are written in `docs/llm.md` and reported to the Apertus team | P1 | TODO |

### 3.15 Demo Support (DEMO)
| ID | Requirement | Prio | Status |
|---|---|---|---|
| DEMO-01 | A seed script creates a demo teacher, a class of ~20 students, a session and realistic attempts with clear gaps | P0 | DONE |
| DEMO-02 | Optional LLM response cache, so the demo scenario works if the API is slow or down | P1 | DONE |

---

## 4. Non-Functional Requirements

| ID | Category | Requirement | Prio | Status |
|---|---|---|---|---|
| NFR-01 | Reproducibility | `docker compose up --build` starts the full stack after `cp .env.example .env` | P0 | WIP |
| NFR-02 | Security | Authorization is enforced server-side on every endpoint; uploads are validated; there are no secrets in git | P0 | DONE |
| NFR-03 | Privacy | Data stays on our infrastructure and the Public AI utility (Switzerland); PRIV rules apply | P0 | DONE |
| NFR-04 | Correctness | Exercise solutions are always computed by code, never by the LLM | P0 | DONE |
| NFR-05 | Performance | Non-LLM endpoints answer in under 300 ms locally; the tutor's first token arrives in under 5 s (measured 0.4–0.6 s with Apertus 8b) | P1 | DONE |
| NFR-06 | Robustness | LLM calls have timeouts and retries, and failures show a clear message in the UI instead of a crash | P0 | DONE |
| NFR-07 | UX | A clean and fluid UI with meaningful animations; `prefers-reduced-motion` is respected | P1 | DONE |
| NFR-08 | Accessibility | Semantic HTML, labelled inputs, keyboard navigation | P1 | DONE |
| NFR-09 | Maintainability | Code rules from `agents/INSTRUCTIONS.md`: typed, documented, no magic numbers, tests | P0 | DONE |
| NFR-10 | Testability | Unit tests for services and helpers; the LLM is mocked; the suite runs offline | P0 | DONE |
| NFR-11 | Documentation | `docs/` is up to date at every commit | P0 | DONE |

---

## 5. Screens

| ID | Role | Screen | Content | Prio | Status |
|---|---|---|---|---|---|
| UI-01 | All | Login / Register | Role and language selection | P0 | DONE |
| UI-02 | Teacher | Class dashboard | Session selector, heatmap, top gaps, AI summary, student list, join code | P0 | DONE |
| UI-03 | Teacher | Session editor | Manual form, JSON import, "Generate with Apertus", preview, publish | P0 | DONE |
| UI-04 | Teacher | Documents | Upload and list, in the session editor | P0 | DONE |
| UI-05 | Teacher | Review and feedback | 👍/👎 and corrections, dataset export | P1 | DONE |
| UI-06 | Student | My sessions | Published sessions of the class, newest first, with status and best score; filters: all, not done, to review, done | P0 | DONE |
| UI-07 | Student | Exercise player | One question at a time, widget, animated feedback, tutor chat panel, documents | P0 | DONE |
| UI-08 | Student | Session page | Start or continue, mastery per skill and its evolution chart, "Review my gaps" with a choice of skills (disabled when all are mastered), course documents of the session | P0 | DONE |

---

## 6. Milestones

| ID | Target | Milestone | Exit criteria | Status |
|---|---|---|---|---|
| M0 | Fri 15:30 | Foundations | Repo skeleton, compose config valid, API key tested, model latency measured, exercise format frozen | WIP |
| M1 | Fri 19:00 | Core loop | AUTH, CLS, FMT, SES-02/03, SOLVE-01..04, DOC-01..04, TUT-01..03 | DONE |
| M2 | Fri 22:00 | AI pipeline | GEN-01..04, STAT-01/02/04 | DONE |
| M3 | Sat 10:00 | Personalization | REM-01..03, PRIV-01, teacher dashboard | DONE |
| M4 | Sat 12:00 | Winning features | P1 items: widgets, feedback/export, i18n, APX, DEMO | WIP |
| M5 | Sat 13:30 | **Feature freeze** | Seed data, cache, README, docs, pitch rehearsal | TODO |
| M6 | Sat 14:00 | Submission | Repository link sent to jury@swiss-ai-weeks.ch | TODO |

**Rule:** at 12:00 on Saturday, every unfinished `P2` item is set to `CUT`, and
unfinished `P1` items are reviewed.

---

## 7. Demo Scenario (3-minute pitch)

1. **Problem (20 s):** schools cannot send minors' data to private AI.
2. **Teacher (40 s):** uploads a course, generates exercises, the verifier rejects a
   wrong one, the teacher validates and publishes.
3. **Student (60 s):** makes a mistake, asks the tutor in German, gets a hint (not
   the answer) citing the French course, then gets a remediation batch.
4. **Teacher (30 s):** the heatmap and AI summary reveal the class gap.
5. **Why public (30 s):** visible pseudonymization, data in Switzerland, feedback
   exported as an open dataset for Apertus.

---

## 8. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Public AI API slow or unavailable | Demo fails | 8b model for chat, response cache (DEMO-02) |
| LLM returns invalid JSON | Generation fails | Schema validation and retry (GEN-03) |
| LLM gives wrong answers | Loss of trust | Solutions computed by code (NFR-04) |
| Scope too large | Nothing finished | Priorities, freeze rule (section 6) |
| Empty stats during the demo | Weak demo | Seed script (DEMO-01) |
| No Docker daemon in the agent container | Compose untested | `docker compose config -q`, and a human runs it on the host |

---

## 9. Glossary

| Term | Meaning |
|---|---|
| Apertus | Open Swiss LLM (EPFL, ETH Zurich, CSCS) |
| Public AI Inference Utility | Public, OpenAI-compatible API serving Apertus (`platform.publicai.co`) |
| Session | An ordered set of exercises published by a teacher to a class |
| Template | JSON exercise definition, possibly parametric |
| Instance | A concrete exercise drawn from a template, with computed solution |
| Skill | Tag identifying the competence an exercise trains (e.g. `fractions.addition`) |
| Mastery | A student's success rate on a skill |
| Remediation | Theory reminder and targeted exercises on a student's weak skills |
| Chunk | Paragraph-sized piece of a teacher document, with a stable ID |
