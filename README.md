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

The schema has seven foreign keys. It enforces valid roles, course difficulty,
enrollment status, numeric ranges, unique prerequisite pairs, and one enrollment
per `(student_id, course_id, semester)`.

GPA uses a 0-100 scale and is the rounded arithmetic mean of grades on completed
enrollments, including failed attempts. A grade of 60 is passing. When no graded
completed enrollment exists, `current_gpa` is `NULL` and the frontend displays
**Not available**. Missing GPA is not treated as a failing GPA in recommendations
or risk analysis.

Passed courses cannot be retaken. A completed failed course can be retaken in a
later semester and does not satisfy prerequisites. Planned courses do not satisfy
prerequisites.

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
- Optional for local backend tests: Python 3.13

Copy the environment template:

```sh
cp .env.example .env
```

On PowerShell:

```powershell
Copy-Item .env.example .env
```

Set a real `GEMINI_API_KEY` and a strong random `JWT_SECRET`. Never commit `.env`.

### Run backend and PostgreSQL

From the repository root:

```sh
docker compose up -d --build
```

Flask is available at `http://localhost:5000`; PostgreSQL is exposed on port 5432.

To run Flask directly instead of Docker:

```sh
py -3.13 -m pip install -r requirements.txt
py -3.13 -m flask --app app.main run --host=0.0.0.0 --port=5000
```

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

Backend unit tests:

```sh
py -3.13 -m unittest discover -s tests -v
py -3.13 -m compileall -q app tests
```

Docker-backed PostgreSQL regressions:

```powershell
$env:RUN_POSTGRES_TESTS = "1"
$env:POSTGRES_TEST_DATABASE_URL = "postgresql://advisor:advisor_password@localhost:5432/smart_university_advisor"
py -3.13 -m unittest tests.test_postgres_regressions -v
```

Frontend checks:

```sh
cd frontend
npm run lint
npm run build
```

## Environment variables

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | Direct local Flask/PostgreSQL connection |
| `GEMINI_API_KEY` | Google Gemini credential |
| `GEMINI_MODEL` | Gemini model name |
| `JWT_SECRET` | JWT signing secret |
| `FLASK_ENV` | Flask environment label |

Docker Compose constructs the Flask database URL from `POSTGRES_USER`,
`POSTGRES_PASSWORD`, and `POSTGRES_DB`.

## Current limitations

- No admin/advisor frontend.
- No bulk transcript or transfer-credit import.
- No API transition from planned to active; active examples currently come from seed data.
- Chat requests are independent; previous displayed messages are not sent as conversation context.
- Department and year level are profile data but do not currently influence recommendation ranking.
- Existing Docker volumes are not automatically migrated when `schema.sql` changes.
- Live AI use requires a valid Gemini key and network access.
