# Smart University Advisor AI

Smart University Advisor AI is a Flask, React, Gemini, and PostgreSQL application
for student-specific course advising. Its AI agent uses function tools to read
real academic data rather than inventing profiles, prerequisites, recommendations,
semester plans, or risk results.

## Architecture

Backend requests follow:

```text
Controller -> Service -> Repository -> PostgreSQL
```

Controllers handle HTTP and authorization, services contain business rules, and
repositories contain SQL. AI requests follow:

```text
React chat -> /agent/query -> AgentService -> Gemini
                                      -> ToolManager -> Tool -> Service
```

Gemini has read and analysis tools only. Adding courses is performed through the
authenticated My Plan REST workflow, not through an AI mutation tool.

## Production server

The container runs gunicorn with the configuration in
[`gunicorn.conf.py`](gunicorn.conf.py) rather than the Flask development
server. Two settings there resolve a conflict that is specific to this
application, and both are required together.

**`preload_app = True` keeps JWTs valid.** Every backend process generates one
random boot ID at startup, and a token signed under a different boot ID is
rejected. If each worker imported the application separately, each would hold a
different boot ID, and one valid token would be accepted or rejected depending
on which worker answered the request. Preloading imports the application once
in the master process, so all workers inherit a single boot ID through `fork()`.

**The `post_fork` hook keeps database connections safe.** Preloading means the
application object is built in the master. A connection pool opened there would
be inherited by every worker as the *same* operating-system sockets, and
concurrent workers would interleave traffic on one connection and corrupt each
other's results. The master is therefore kept connection-free, and each worker
opens its own pool in `post_fork`, after the fork boundary. `worker_exit`
returns those connections when a worker stops, because workers are normally
terminated by a signal and cannot rely on `atexit`.

Where the pool is opened, per run mode:

| Run mode | Master process | Each worker |
|---|---|---|
| `gunicorn --config gunicorn.conf.py app.main:app` | no pool | `post_fork` opens one |
| `flask run` / `python -m app.main` (single process) | `create_app()` opens one | n/a |

The switch between the two is the `ADVISOR_DEFER_POOL_INIT` environment
variable, which `gunicorn.conf.py` sets before gunicorn imports the
application. `create_app()` also accepts an explicit `initialize_pool`
argument, which tests use to build an application without a database.

Opening the pool during startup rather than lazily on first use means a bad
`DATABASE_URL` fails the boot immediately instead of surfacing as a 500 for
whoever sends the first request.

Gunicorn is Unix-only, so this is the container's run mode. On Windows the
local path uses the Flask development server instead, as described under Setup.

## Database

The schema in [`app/database/schema.sql`](app/database/schema.sql) contains seven
tables:

| Table | Purpose |
|---|---|
| `users` | Accounts, bcrypt password hashes, and roles |
| `students` | Student number, department, year level, GPA, and credit limit |
| `instructors` | Instructor details |
| `courses` | Catalog, credit, difficulty, and workload data |
| `course_prerequisites` | Required courses and minimum grades |
| `enrollments` | Planned, active, completed, or dropped course attempts |
| `grades` | Official grade and pass result for an enrollment |

The schema declares 12 CHECK constraints (each named `chk_*`), 8 UNIQUE, 7 FOREIGN
KEY, and 7 PRIMARY KEY constraints. Together they enforce valid roles, course
difficulty, enrollment status, numeric ranges, unique prerequisite pairs, and one
enrollment per `(student_id, course_id, semester)`.

GPA uses a 0-100 scale and is the rounded arithmetic mean of grades on completed
enrollments, including failed attempts. A grade of 60 is passing. When no graded
completed enrollment exists, `current_gpa` is `NULL` and the frontend displays
**Not available**. Missing GPA is not treated as a failing GPA in recommendations
or risk analysis.

Passed courses cannot be retaken. A completed failed course can be retaken in a
later semester and does not satisfy prerequisites. Planned courses do not satisfy
prerequisites.

> Four seed enrollments intentionally violate a prerequisite rule —
> `S2026002/CS201`, `S2026005/CS102`, `S2026007/CS202`, and `S2026008/CS301` —
> because `seed.sql` inserts records directly and bypasses `EnrollmentService`
> validation. They are kept deliberately so risk analysis can be demonstrated
> detecting academically ineligible enrollments; each row is commented in
> `seed.sql`, and `POST /students/<id>/risk-analysis` returns `200` for all four
> with a message such as `CS202 is missing prerequisites: CS201`.

| Student | Course | Status | Prerequisite | Required | Actual |
|---|---|---|---|---|---|
| S2026002 | CS201 | active | CS102 | 60 | 55 |
| S2026005 | CS102 | planned | CS101 | 60 | not completed |
| S2026007 | CS202 | planned | CS201 | 60 | 58 |
| S2026008 | CS301 | active | CS202 | 70 | 69 |

These rows were kept rather than corrected. Correcting the grades would have
changed the stored GPA of `S2026002`, `S2026007`, and `S2026008`, contradicting
the GPA figures published under Seed accounts, and the violations are what makes
risk-analysis detection demonstrable on seed data.

## Authentication and authorization

Registration always creates a `student` user and its linked student profile in
one transaction. The default profile is:

- Department: `Undeclared`
- Year level: `1`
- GPA: unavailable
- Maximum credit limit: `20`

Login returns a signed HS256 JWT containing `user_id`, `email`, `role`, the
linked `student_id`, and a process-local `server_boot_id`. Tokens expire after
24 hours. The backend generates one cryptographically random boot ID when its
application process starts and rejects tokens issued under an earlier boot ID.
`JWT_SECRET` remains the stable environment-controlled signing secret; it is not
rotated during restarts.

Students may access only their own student records. The self-service endpoints
derive identity from the JWT and do not trust `student_id` from a request body.
Advisors and admins may access student read endpoints and are the only roles
allowed to create official enrollments, record grades, or delete official
enrollments.

The AI endpoint authorizes its top-level `student_id`, and every student-scoped
tool call must use that same ID.

## Student-managed data and official records

### Students can

- Update department, year level, and maximum credit limit.
- Browse the course catalog and eligible courses.
- Request course recommendations and semester-plan previews.
- Run academic-risk analysis.
- List, add, and remove their own planned enrollments through My Plan.
- Ask the AI advisor to read and analyze their academic data.

Adding a planned course reuses `EnrollmentService`. It enforces prerequisites,
passed-course restrictions, duplicate and retake rules, and the configured
per-semester credit limit.

### Admins and advisors manage

- Official grades.
- Completed and failed course attempts.
- Previous academic history and verified transfer credit.
- Corrections to official academic records.

Students cannot edit grades, GPA, completed courses, or prerequisite history
because those records determine eligibility, credit completion, retake rules, and
academic standing.

There is currently no admin/advisor frontend or dedicated bulk transcript import.
Staff operations use the protected enrollment API. A full staff interface remains
outside the current student-focused scope.

### New student workflow

1. Register; the frontend signs in the new account and opens Profile.
2. Complete department, year level, and credit limit.
3. Browse eligible courses.
4. Use recommendations or build a semester-plan preview.
5. Add selected eligible courses through My Plan.
6. Ask the AI to inspect the profile, available courses, plan options, or risk.

With no prior history, prerequisite-dependent courses remain unavailable and GPA
is shown as Not available.

### Existing or transferred student workflow

1. Register and complete the editable Profile fields after Profile opens.
2. Contact an admin or advisor.
3. Provide the required transcript or transfer documentation.
4. Staff verifies and records official history.
5. Use recommendations and planning after the verified records are available.

Until staff enters that history, it cannot satisfy prerequisites or contribute to
GPA.

## API endpoints

The Flask application exposes 18 route operations.

### Authentication

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/auth/register` | Register a student account and linked profile |
| `POST` | `/auth/login` | Verify credentials and return JWT plus user |

### Courses

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/courses` | Search the catalog |
| `GET` | `/courses/<course_id>/details` | Course, instructor, and prerequisites |

Course catalog routes are public.

### Student reads and analysis

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/students/<student_id>/profile` | Profile and academic identity |
| `GET` | `/students/<student_id>/academic-summary` | GPA, credits, and status counts |
| `GET` | `/students/<student_id>/available-courses` | Currently eligible courses |
| `POST` | `/students/<student_id>/course-recommendations` | Ranked eligible courses |
| `POST` | `/students/<student_id>/semester-plan` | Credit-limited plan preview |
| `POST` | `/students/<student_id>/risk-analysis` | Risk for selected courses |

### Student self-service

| Method | Path | Purpose |
|---|---|---|
| `PATCH` | `/students/me/profile` | Update department, year, and credit limit |
| `GET` | `/students/me/planned-enrollments` | List the JWT student's plan |
| `POST` | `/students/me/planned-enrollments` | Add an eligible planned course |
| `DELETE` | `/students/me/planned-enrollments/<enrollment_id>` | Remove an owned planned course |

### Official enrollment records

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/enrollments` | Create an enrollment; advisor/admin only |
| `PATCH` | `/enrollments/<enrollment_id>/grade` | Record/update grade; advisor/admin only |
| `DELETE` | `/enrollments/<enrollment_id>` | Delete and recalculate GPA; advisor/admin only |

### AI

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/agent/query` | Authenticated Gemini advising request |

### Required request fields

The frontend fills these in, but they matter when calling the API directly.
Four endpoints reject a request that omits a required field, with a `400` naming
the field:

| Endpoint | Required JSON |
|---|---|
| `POST /auth/login` | `{"email": ..., "password": ...}` |
| `POST /agent/query` | `{"student_id": 1, "message": "..."}` — the field is `message`, not `query` |
| `POST /students/<id>/risk-analysis` | `{"course_ids": [3]}` — course IDs, not course codes |
| `POST /students/me/planned-enrollments` | `{"course_id": 9, "semester": "2026B"}` |

`POST /students/<id>/course-recommendations` and
`POST /students/<id>/semester-plan` accept `{}` and fall back to defaults;
the latter reads `max_credits` and `preferred_difficulty`.

## Error responses

Every error the API returns is JSON, using the same shape the services already
use for their own errors:

```json
{ "error": "Resource not found" }
```

| Situation | Status | Body |
|---|---|---|
| Unknown path | `404` | `{"error": "Resource not found"}` |
| Wrong HTTP method for a real path | `405` | `{"error": "Method not allowed"}` |
| `abort(4xx)` or a routing error | original code | the exception's own description |
| Unhandled exception | `500` | `{"error": "Internal server error"}` |

Flask renders HTML for these by default, which the frontend cannot parse; it
would fall back to a generic "Something went wrong" message instead of the real
reason.

The catch-all handler is registered for `Exception`, which Flask also consults
for `HTTPException` subclasses because `Exception` is in their inheritance
chain. Treating those as unexpected crashes would rewrite every deliberate
`400`, `401`, `403`, and `409` into a `500`, so `HTTPException` is detected and
passed through with its own status code and description intact. Only a genuine
unhandled exception becomes a `500`.

Unhandled exceptions are written to the application log with a full traceback.
The client receives only the fixed message above: no traceback, no SQL, and no
table names.

## Gemini tools

The agent exposes eight read and analysis tools:

1. `get_student_profile`
2. `get_academic_summary`
3. `get_available_courses`
4. `get_course_recommendations`
5. `build_semester_plan`
6. `analyze_academic_risk`
7. `get_course_details`
8. `search_courses`

The manual function-call loop preserves model function-call content, returns
function responses using Gemini tool content, supports multiple responses in one
tool turn, and stops after six tool-call steps.

A useful demonstration prompt is:

> Inspect my profile and available courses, build a plan of at most 8 credits,
> and analyze its risk.

This can exercise four tools in one grounded chain without changing the database.

## Frontend

The React/Vite frontend contains:

- Register
- Login
- Courses and risk analysis
- Profile and academic setup
- My Plan
- AI Advisor chat

Authenticated state is stored in browser `sessionStorage`, so it survives normal
navigation and refreshes in the same tab. Closing the tab or window ends the
browser session. Restarting the Flask backend changes its boot ID and invalidates
all existing JWTs, so users must log in again after a backend restart. A restored
token is validated against the authenticated student profile endpoint before
protected pages render. Temporary backend failures show a retry state without
deleting the stored token; invalid or forbidden tokens are cleared. Protected
routes redirect signed-out users to Login. Student IDs come from the authenticated
login response rather than manual UI input.

## Setup

### Requirements

- Docker Desktop with Docker Compose v2
- Node.js and npm
- A Gemini API key
- Optional for running the backend or its tests outside Docker: Python 3.13 or
  newer. The container image is `python:3.13-slim`; the commands below use
  `python`, so use whichever launcher resolves to a suitable interpreter on your
  machine (`py -3` on Windows, `python3` on many Linux distributions).

Copy the environment template:

```sh
cp .env.example .env
```

On PowerShell:

```powershell
Copy-Item .env.example .env
```

Then fill in the two values the template cannot supply for you.

`GEMINI_API_KEY` comes from [Google AI Studio](https://aistudio.google.com/apikey):
sign in, click **Create API key**, and paste the value. It is required for
`POST /agent/query` and for the AI Advisor page: there is no offline fallback,
and leaving the placeholder in place makes that endpoint return
`502 {"error": "Gemini request failed"}`. Every other page — login, profile,
courses, risk analysis, and My Plan — works without a key.

`JWT_SECRET` must be at least 32 characters or the application refuses to start.
Generate one and paste it over the placeholder:

```sh
python -c "import secrets; print(secrets.token_hex(32))"
```

Fill these in before starting the stack. If you edit `.env` after the containers
are already running, re-run `docker compose up -d`: Compose reads `.env` when it
creates a container, so `docker compose restart` restarts the old process with
the old values and the change appears to have no effect.

Never commit `.env`; it is already listed in `.gitignore`.

### Seed accounts

> **Demo data for evaluation only.** These are fictional students with a single
> shared password. Never deploy this seed data, and never reuse this password in
> any environment that holds real data.

All 13 seed users in [`app/database/seed.sql`](app/database/seed.sql) share one
bcrypt hash on purpose, so a reviewer can sign in as any account without extra
setup. The password is case-sensitive:

```text
Test1234!
```

The hash is cost 12, matching the default that `bcrypt.gensalt()` produces, so it
validates through the normal `bcrypt.checkpw` path in `AuthService.login` with no
special handling.

#### Student accounts

Sign in at `POST /auth/login` with `{"email": ..., "password": "Test1234!"}`.

| Email | Password | What this account shows a reviewer |
|---|---|---|
| `adam@example.com` | `Test1234!` | **S2026001 — GPA 86.50.** Consistent high achiever: 4 passed courses, 1 active. Good default for demonstrating a healthy profile and low-risk plans. |
| `sara@example.com` | `Test1234!` | **S2026002 — GPA 58.50.** Failing GPA: 1 passed, 1 failed, 1 active. Triggers the below-60 GPA warning and the repeat/recovery advice path. |
| `noa@example.com` | `Test1234!` | **S2026003 — GPA 77.33.** Mid-range student with a planned course: 3 passed, 1 planned. Shows the My Plan workflow against an existing record. |
| `daniel@example.com` | `Test1234!` | **S2026004 — GPA 90.17.** Highest GPA in the seed: 6 passed, 1 active. Best case for prerequisite-unlocked advanced recommendations. |
| `maya.student@example.com` | `Test1234!` | **S2026005 — GPA `NULL`.** New student with no grades: 1 active, 1 planned. The "Not available" GPA state, and proof that a missing GPA is excluded from the risk score instead of defaulting to 0. |
| `omer@example.com` | `Test1234!` | **S2026006 — GPA 81.86.** Most credit hours completed: 7 passed, 1 active. Useful for credit-limit and workload behaviour. |
| `lian@example.com` | `Test1234!` | **S2026007 — GPA 64.00.** Retake case: 2 passed, 1 failed, 1 planned. Shows prerequisite-driven repeat rules. |
| `yaron@example.com` | `Test1234!` | **S2026008 — GPA 73.75.** Deliberately near the 70 threshold: 4 passed, 1 active. Shows borderline-threshold handling. |
| `tamar@example.com` | `Test1234!` | **S2026009 — GPA 89.00.** Strong beginner with a single completed course. Shows advising with a very short history. |
| `eitan@example.com` | `Test1234!` | **S2026010 — GPA 79.20.** Advanced student with no active courses: 5 passed. Shows a clean starting point for building a new semester plan. |

#### Staff accounts

| Email | Password | Role | What this account shows a reviewer |
|---|---|---|---|
| `admin@example.com` | `Test1234!` | `admin` | Full administrative access, including official enrollment-record endpoints that students cannot reach. |
| `advisor@example.com` | `Test1234!` | `advisor` | Advisor access to any student's profile and analysis — the cross-student authorization path. |
| `senior.advisor@example.com` | `Test1234!` | `advisor` | Second advisor account, for checking that advisor access is role-based and not tied to one user. |

> GPA values are stored in `students.current_gpa` and are the rounded average of
> grades on **completed** enrollments only. Active and planned courses have no
> grade and are excluded, which is why `S2026005` is `NULL` rather than `0`.

### Run backend and PostgreSQL

From the repository root:

```sh
docker compose up -d --build
```

Flask is served by gunicorn at `http://localhost:5000`; PostgreSQL is published on
port **5434**.

The database is published on 5434 rather than the usual 5432 because a PostgreSQL
server installed directly on the host normally owns 5432, and a second cluster
owns 5433. The host server would answer on the published port instead of the
container and reject the Compose credentials, which surfaces as
`password authentication failed for user "advisor"` — an error that reads like a
wrong password rather than a port collision. Only the host side of the mapping
moved: inside the Compose network the database still listens on 5432, and the
Flask container reaches it as `db:5432`.

After changing `schema.sql` or `seed.sql`, the PostgreSQL init scripts only run on
an empty volume, so the volume must be dropped first. This deletes all data:

```sh
docker compose down -v && docker compose up -d --build
```

To run Flask directly instead of Docker, with the stack's database still running:

```sh
python -m pip install -r requirements.txt
python -m flask --app app.main run --host=0.0.0.0 --port=5000
```

This path uses `DATABASE_URL` from `.env`, which already points at
`localhost:5434`. The container runs gunicorn instead of the Flask development
server, and gunicorn is not an option for this local path on Windows: it imports
the Unix-only `fcntl` module at startup.

### Run the frontend

In a second terminal:

```sh
cd frontend
npm install
npm run dev
```

Open the URL printed by Vite, normally `http://localhost:5173`.

If PowerShell blocks `npm.ps1`, use:

```powershell
cmd /c "npm install"
cmd /c "npm run dev"
```

Vite proxies `/auth`, `/agent`, `/students`, `/courses`, and `/enrollments` to
Flask on port 5000.

### Run tests

The full suite is 242 tests. It runs on the host, not inside the container, so
the Python dependencies must be installed first even if you have only ever used
the Docker path:

```sh
python -m pip install -r requirements.txt
```

Without this, `unittest` collects a fraction of the suite and reports import
errors such as `ModuleNotFoundError: No module named 'flask'` rather than a
missing-dependency message.

Reaching all 242 with no skips also needs a running database, because the
PostgreSQL regressions skip themselves without one. Start the stack first with
`docker compose up -d --build`, then:

```powershell
$env:RUN_POSTGRES_TESTS = "1"
$env:DATABASE_URL = "postgresql://advisor:advisor_password@localhost:5434/smart_university_advisor"
$env:POSTGRES_TEST_DATABASE_URL = $env:DATABASE_URL
python -m unittest discover -s tests -v
python -m compileall -q app tests
```

Both variables are required. `POSTGRES_TEST_DATABASE_URL` is what the regression
module connects with, while `DATABASE_URL` is what the application itself reads;
a few tests exercise the real repositories and fail with
`RuntimeError: DATABASE_URL environment variable is required` without it. Setting
them in the shell overrides `.env` for that session and keeps the two in step.

Without `RUN_POSTGRES_TESTS`, the suite still passes but reports skips.

To run the same suite inside the Compose network instead — useful if the host
ports are contested, since it never touches them:

```powershell
docker compose run --rm --no-deps -v "${PWD}:/src" -w /src `
  -e RUN_POSTGRES_TESTS=1 `
  -e DATABASE_URL="postgresql://advisor:advisor_password@db:5432/smart_university_advisor" `
  -e POSTGRES_TEST_DATABASE_URL="postgresql://advisor:advisor_password@db:5432/smart_university_advisor" `
  --entrypoint sh flask -c "python -m unittest discover -s tests"
```

If a run still fails with `password authentication failed for user "advisor"`, a
host PostgreSQL is answering instead of the container. Check which process owns
the port the URL points at:

```powershell
Get-NetTCPConnection -LocalPort 5434 -State Listen |
  ForEach-Object { (Get-Process -Id $_.OwningProcess).ProcessName }
```

A Docker-owned process is expected. If a `postgres` process appears instead,
change the published port in [`docker-compose.yml`](docker-compose.yml) and
`DATABASE_URL` together.

Frontend checks:

```sh
cd frontend
npm run lint
npm run build
```

## Environment variables

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | Direct local Flask/PostgreSQL connection; points at `localhost:5434` |
| `GEMINI_API_KEY` | Google Gemini credential, from Google AI Studio |
| `GEMINI_MODEL` | Gemini model name |
| `JWT_SECRET` | JWT signing secret; **at least 32 characters** |
| `FLASK_ENV` | Flask environment label |
| `GUNICORN_WORKERS` | Optional worker count; defaults to `4` |

Docker Compose constructs the Flask database URL from `POSTGRES_USER`,
`POSTGRES_PASSWORD`, and `POSTGRES_DB`, so `DATABASE_URL` matters only for the
non-Docker path and for the tests.

`JWT_SECRET` must be at least 32 characters. HS256 derives a SHA-256 HMAC key
from it, so a shorter secret weakens the signature, and PyJWT emits an
`InsecureKeyLengthWarning` on every encode and decode. The application rejects a
short secret at startup rather than logging a warning on every request. Generate
one with:

```sh
python -c "import secrets; print(secrets.token_hex(32))"
```

`JWT_SECRET` also has to stay stable: changing it invalidates every token already
issued.

Keep `.env` free of a byte-order mark. A BOM becomes part of the first key's
name, so the first variable in the file is silently missing at runtime while
every other variable loads normally. On PowerShell, `Copy-Item` and
`Set-Content -Encoding utf8NoBOM` are safe; plain `>` redirection is not.

## Current limitations

- No admin/advisor frontend.
- No bulk transcript or transfer-credit import.
- No API transition from planned to active; active examples currently come from seed data.
- Chat requests are independent; previous displayed messages are not sent as conversation context.
- Department and year level are profile data but do not currently influence recommendation ranking.
- Existing Docker volumes are not automatically migrated when `schema.sql` changes.
- Live AI use requires a valid Gemini key and network access.
- No rate limiting on `POST /agent/query`. Every request spends real Gemini
  quota, so any authenticated student can drain it with a simple loop. A limit
  is deliberately not implemented in-process: gunicorn runs four workers, each
  with its own memory, so a per-process counter would enforce roughly four
  times the intended limit and would vary with whichever worker answered the
  request. Enforcing one shared limit correctly needs shared state such as
  Redis behind Flask-Limiter, which adds an infrastructure dependency the
  project does not otherwise need. The gap is documented rather than papered
  over with a limiter that does not actually limit.
- Semester plans are budgeted by credits, not by weekly hours. `build_semester_plan`
  accepts only `max_credits` and `preferred_difficulty`; there is no weekly-hours
  parameter, and `estimated_weekly_hours` is a total it reports, never a budget it
  enforces. A request phrased in hours therefore cannot be honoured as a hard limit
  — asking for "at most 8 weekly hours" returns a plan that respects a credit
  budget and reports whatever hours it happens to sum to (observed: 6 credits and
  14 weekly hours). Risk analysis compares workload against a fixed threshold of
  30 weekly hours, not against the figure the user asked for, so a total that
  overshoots the request but stays under 30 is reported as low risk rather than as
  an exceeded limit.
