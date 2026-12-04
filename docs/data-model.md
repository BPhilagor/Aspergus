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

## Planned tables

`document`, `doc_chunk`, `exercise_session`, `exercise`, `attempt`,
`chat_message` and `feedback` will be added with DOC, SES, SOLVE, TUT and FB.
See `PLAN.md` section 6 for the draft.
