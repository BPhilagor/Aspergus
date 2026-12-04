# Backend API

All routes are prefixed with **`/api`**. In production nginx proxies `/api/` to
the backend; in development Vite does. `GET /health` also exists without the
prefix, for container healthchecks. FastAPI serves an OpenAPI explorer at `/docs`.

## Conventions

- **Authentication:** an HttpOnly, `SameSite=Lax` session cookie (`SESSION_COOKIE_NAME`,
  default `lp_session`), set by register and login. `Secure` follows
  `SESSION_COOKIE_SECURE`. The server stores only a SHA-256 hash of the token.
- **Errors** always use the same body:

  ```json
  { "code": "invalid_credentials", "message": "Invalid email or password", "details": [] }
  ```

  `details` lists field problems as `{ "loc": [...], "message": "..." }`.

| HTTP | `code` values |
|---|---|
| 401 | `not_authenticated`, `invalid_credentials` |
| 403 | `forbidden` (wrong role) |
| 404 | `not_found`, `invalid_join_code` |
| 409 | `email_taken`, `already_member` |
| 422 | `validation_error`, `invalid_template` |

## Endpoints

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| GET | `/health` | none | | `{status: "ok"}` |
| POST | `/auth/register` | none | `{email, password (8–128), display_name, role: teacher\|student, language?: fr\|de\|it\|en}` | `201 User` and session cookie |
| POST | `/auth/login` | none | `{email, password}` | `User` and session cookie |
| POST | `/auth/logout` | optional | | `204`, session revoked and cookie cleared |
| GET | `/me` | user | | `User` |
| POST | `/classes` | teacher | `{name}` | `201 Class` with `join_code` |
| GET | `/classes` | user | | `Class[]`: owned (teacher) or joined (student) |
| POST | `/classes/join` | student | `{join_code}` (6 chars, case-insensitive) | `Class` |
| GET | `/classes/{id}` | owner or member | | `Class` (`404` if not visible) |
| GET | `/classes/{id}/students` | owner teacher | | `Student[]`, sorted by name |

## Schemas

```ts
User    = { id, email, display_name, role: "teacher" | "student", language: "fr" | "de" | "it" | "en" }
Class   = { id, name, teacher_id, join_code: string | null }   // join_code only for the owner
Student = { id, display_name }
```

Emails are stored lower-cased. A class that exists but is not visible to the
caller returns `404`, so its existence is not leaked (CLS-04).
