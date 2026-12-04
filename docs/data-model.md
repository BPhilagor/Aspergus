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

## Planned tables

`document`, `doc_chunk`, `chat_message` and `feedback` will be added with DOC,
TUT and FB. See `PLAN.md` section 6 for the draft.
