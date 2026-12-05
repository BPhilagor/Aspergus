# Data Model

SQLite through SQLModel (`backend/app/models/`). Tables are created at startup
with `SQLModel.metadata.create_all` (no migrations, D-23). Foreign keys are
enforced (`PRAGMA foreign_keys=ON`) and cascade on delete. Times are stored in UTC.

## Tables

### `user`
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| email | str ≤ 254, unique, indexed | Lower-cased |
| password_hash | str | argon2id, never the plain password |
| display_name | str ≤ 80 | |
| role | `teacher` \| `student` | |
| language | `fr` \| `de` \| `it` \| `en` | Preferred UI language |
| created_at | datetime | |

### `authsession`
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| token_hash | str, unique | SHA-256 of the cookie token |
| user_id | FK → user | cascade |
| created_at, expires_at | datetime | TTL: `SESSION_TTL_HOURS` |

### `classroom`
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| name | str ≤ 120 | |
| teacher_id | FK → user | cascade |
| join_code | str(6), unique | Letters and digits without look-alikes (no 0/O/1/I/L) |
| created_at | datetime | |

### `classmembership`
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| class_id | FK → classroom | cascade |
| student_id | FK → user | cascade; unique with `class_id` |
| joined_at | datetime | |

### `exercisesession`
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| class_id | FK → classroom | cascade |
| title | str ≤ 120 | |
| description | str ≤ 2000 | |
| language | `fr` \| `de` \| `it` \| `en` | |
| published | bool | Students only see published sessions |
| created_at | datetime | |

### `exercise`
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| session_id | FK → exercisesession | cascade |
| position | int | Order in the session, from 0 |
| template | JSON | Validated template (`exercise-format.md`) |
| skill | str, indexed | Copy of `template.skill`, for statistics |
| origin | `teacher` \| `llm` | |
| validated | bool | `false` for LLM output until the teacher reviews it (GEN-04) |
| generation_id | FK → generationrun, nullable | Run that produced it; set null if the run is deleted |
| created_at | datetime | |

### `attempt`
One row per instance served to a student (SOLVE-04).

| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| student_id | FK → user | cascade |
| exercise_id | FK → exercise | cascade |
| session_id | FK → exercisesession | cascade |
| skill | str, indexed | Copy of the exercise skill at serving time |
| seed | int | Rebuilds the exact instance (values and option order) |
| values | JSON | Drawn values, for statistics and the tutor |
| answer | str ≤ 100, nullable | `null` while pending |
| correct | bool, nullable | |
| misconception | str, nullable | Tag of the chosen wrong MCQ option |
| hints_used | int | |
| served_at, answered_at | datetime | Duration = `answered_at − served_at` |

### `sessionround`
One row each time a student restarts a session (SOLVE-07). A round holds the student's attempts
in the session with an id above `after_attempt_id` (the first round starts at 0); later rounds
start after every earlier attempt. Old attempts are kept, so statistics count every round.

| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| student_id | FK → user | cascade |
| session_id | FK → exercisesession | cascade |
| after_attempt_id | int | Highest attempt id of the student in the session at restart |
| started_at | datetime | |

### `sessionskill`
Attempts needed to validate a skill of a session (D-59). A row exists only when the teacher
changed the default (the number of validated exercises of the skill in the session).

| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| session_id | FK → exercisesession | cascade; unique with `skill` |
| skill | str ≤ 100 | Skill tag |
| required | int | 1–30 |

### `document`
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| session_id | FK → exercisesession | cascade; documents belong to a session (D-58) |
| title | str ≤ 200 | Display title |
| filename | str ≤ 200 | Sanitized base name of the upload, display only |
| stored_name | str, unique | Random name of the file in `UPLOAD_DIR` (never the uploaded name) |
| kind | `pdf` \| `md` \| `txt` | |
| size_bytes | int | |
| created_at | datetime | |

### `documentchunk`
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| document_id | FK → document | cascade |
| index | int | Order in the document; citation label `doc:<document_id>#<index>` |
| text | str | About 200–1200 characters |

### `assistantconversation`
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| user_id | FK → user | cascade; the latest conversation is the current one |
| created_at | datetime | |

### `assistantmessage`
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| conversation_id | FK → assistantconversation | cascade |
| user_id | FK → user | cascade |
| role | `user` \| `assistant` | |
| content | str | As shown to the user (real names; only the sanitized text is sent to the model) |
| page_path | str (≤ 200) | Page the message was written on |
| attempt_id | FK → attempt, nullable | Set next to an exercise: the tutor rules applied (TUT-06); cascade |
| citations | JSON list | Chunk labels cited in a reply |
| actions | JSON list | Checked actions of a reply (`navigate`, `fill_form`) |
| model | str, nullable | Model ID of a reply |
| prompt_version | str, nullable | e.g. `assistant_system@2` |
| created_at | datetime | |

### `generationrun`
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| session_id | FK → exercisesession | cascade |
| teacher_id | FK → user | cascade |
| model | str | Generation model ID |
| prompt_version | str | e.g. `generator_system@1` |
| request | JSON | `GenerationRequest`, objectives pseudonymized |
| rejected | JSON list | Templates refused by the verifier, with their issues |
| created_count | int | Exercises stored |
| llm_calls | int | Model calls, including validation retries and the repair round |
| created_at | datetime | |

Adding `exercise.generation_id` changes an existing table: with no migrations (D-23),
delete an older SQLite database (the `app-data` volume) to recreate the schema.

### `remediation`
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| class_id | FK → classroom | cascade |
| student_id | FK → user | cascade |
| session_id | FK → exercisesession, unique | cascade; the private practice session |
| source_session_id | FK → exercisesession | cascade; class session the review was started from (D-58) |
| skills | JSON list | Reviewed skill tags |
| reminder | str, nullable | Theory reminder; null if the model was unavailable |
| citations | JSON list | Chunk labels cited in the reminder |
| model | str, nullable | |
| prompt_version | str, nullable | e.g. `remediation_system@1` |
| created_at | datetime | |

### `generatedtemplate`
| Column | Type | Notes |
|---|---|---|
| exercise_id | FK → exercise, PK | cascade |
| generation_id | FK → generationrun | cascade |
| template | JSON | Template as accepted from the model, before any teacher edit |

### `translation`
Translations of course content made once by the model and reused (TRL-01, D-66).

| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| kind | `exercise` \| `chunk` \| `session` | Which texts, in which order (`services/translation_store.py`) |
| source_hash | str(64) | SHA-256 of the kind and the source texts; unique with `kind` and `target_language`. Review copies share it; an edited source gets a new row |
| target_language | `fr` \| `de` \| `it` \| `en` | |
| texts | JSON `string[]` | Translated texts, same count and placeholders as the source |
| model | str | |
| prompt_version | str | `translation@1` |
| created_at | datetime | |

### `feedback`
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| class_id | FK → classroom | cascade |
| teacher_id | FK → user | cascade; unique with `kind` and `target_id` |
| kind | `exercise` \| `tutor_reply` | |
| target_id | int | Exercise id or assistant message id (a reply written next to an exercise) |
| rating | `up` \| `down` | |
| comment | str ≤ 2000 | Teacher's comment or correction (pseudonymized at export) |
| model, prompt_version | str, nullable | Provenance of the rated output |
| input | JSON | Pseudonymized model input (generation request, or exercise and question) |
| output | JSON | Pseudonymized model output (original template, or reply) |
| correction | JSON, nullable | Teacher-edited template when it differs from the original |
| created_at, updated_at | datetime | |
