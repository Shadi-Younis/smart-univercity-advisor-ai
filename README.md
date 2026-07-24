# Smart University Advisor AI

Smart University Advisor AI is a Flask backend for an agentic academic advisor that answers student-specific questions from a real PostgreSQL database. It uses Gemini function calling to retrieve profiles, academic history, course eligibility, recommendations, semester plans, and risk analysis instead of inventing academic data.

## Table of contents

- [Architecture overview](#architecture-overview)
- [Database schema and ERD](#database-schema-and-erd)
- [API endpoints](#api-endpoints)
- [AI agent and function tools](#ai-agent-and-function-tools)
- [Authentication](#authentication)
- [Student-managed data and official academic records](#student-managed-data-and-official-academic-records)
- [Setup](#setup)
- [Docker setup](#docker-setup)
- [Running tests](#running-tests)
- [Environment variables](#environment-variables)
- [Frontend](#frontend)
- [Known limitations](#known-limitations)

## Architecture overview

HTTP requests flow through a layered `Controller -> Service -> Repository -> Database` architecture: controllers handle Flask request/response concerns, services contain application logic, repositories execute PostgreSQL queries, and the database enforces relational integrity. The separate AI layer combines `GeminiClient`, `ToolManager`, and the registered `FunctionTools`; Gemini selects tools, the manager validates and dispatches calls, and tool results are returned to Gemini until it produces a grounded answer.

## Database schema and ERD

The schema is defined in [`app/database/schema.sql`](app/database/schema.sql) and contains seven tables.

```mermaid
erDiagram
    USERS {
        BIGSERIAL id PK
        VARCHAR(120) name
        VARCHAR(180) email UK
        VARCHAR(255) password_hash
        VARCHAR(30) role
        TIMESTAMP created_at
    }

    INSTRUCTORS {
        BIGSERIAL id PK
        VARCHAR(120) name
        VARCHAR(180) email UK
        VARCHAR(120) department
        NUMERIC rating "NUMERIC(2,1), default 0"
    }

    STUDENTS {
        BIGSERIAL id PK
        BIGINT user_id FK,UK
        VARCHAR(50) student_number UK
        VARCHAR(120) department
        INT year_level
        NUMERIC current_gpa "NUMERIC(5,2), default 0"
        INT max_weekly_credits "default 20"
    }

    COURSES {
        BIGSERIAL id PK
        VARCHAR(30) code UK
        VARCHAR(160) name
        VARCHAR(120) department
        INT credits
        VARCHAR(30) difficulty_level
        INT estimated_weekly_hours
        TEXT description
        BIGINT instructor_id FK
    }

    COURSE_PREREQUISITES {
        BIGSERIAL id PK
        BIGINT course_id FK
        BIGINT prerequisite_course_id FK
        NUMERIC minimum_grade "NUMERIC(5,2), default 60"
    }

    ENROLLMENTS {
        BIGSERIAL id PK
        BIGINT student_id FK
        BIGINT course_id FK
        VARCHAR(30) semester
        VARCHAR(30) status
        TIMESTAMP enrolled_at
    }

    GRADES {
        BIGSERIAL id PK
        BIGINT enrollment_id FK,UK
        NUMERIC grade "NUMERIC(5,2)"
        BOOLEAN passed
        TIMESTAMP graded_at
    }

    USERS ||--o| STUDENTS : has_profile
    INSTRUCTORS o|--o{ COURSES : teaches
    COURSES ||--o{ COURSE_PREREQUISITES : target_course
    COURSES ||--o{ COURSE_PREREQUISITES : prerequisite
    STUDENTS ||--o{ ENROLLMENTS : has
    COURSES ||--o{ ENROLLMENTS : includes
    ENROLLMENTS ||--o| GRADES : receives
```

| Table | Purpose |
|---|---|
| `users` | Stores identities, password hashes, roles, and account creation times. |
| `instructors` | Stores instructor contact details, departments, and ratings. |
| `students` | Extends a user with a student number, academic profile, GPA, and credit limit. |
| `courses` | Stores catalog details, workload, difficulty, description, and optional instructor assignment. |
| `course_prerequisites` | Models directed course prerequisites and their minimum passing grades. |
| `enrollments` | Records a student's course registration for a semester and its status. |
| `grades` | Stores the optional one-to-one grade and pass result for an enrollment. |

The schema also constrains user roles to `student`, `advisor`, or `admin`; difficulty to `easy`, `medium`, or `hard`; enrollment status to `planned`, `active`, `completed`, or `dropped`; and GPA/grade/rating/credit values to their declared ranges. A course cannot require itself, prerequisite pairs are unique, and each `(student_id, course_id, semester)` enrollment is unique.

GPA uses the existing 0–100 percentage scale and is the rounded arithmetic mean
of all grades on completed enrollments, including failed attempts; a student with
no graded completed courses has a GPA of `0`. A grade of 60 is passing. Passed
courses cannot be retaken, while a completed failed course may be retaken and
does not satisfy prerequisites. Active and planned courses cannot be enrolled
again and are excluded from availability, recommendations, and new semester
plans; planned courses never satisfy prerequisites.

## API endpoints

The current Flask application registers 14 application routes.

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/auth/register` | Register a hashed-password user account with the forced `student` role. |
| `POST` | `/auth/login` | Validate credentials and return a signed JWT plus user information. |
| `POST` | `/agent/query` | Ask Gemini an advising question for a `student_id`; requires a bearer token, and students may only query their own `student_id`. |
| `GET` | `/courses` | Search courses by optional department, difficulty, credits, or instructor filters. |
| `GET` | `/courses/<int:course_id>/details` | Retrieve one course with its instructor and prerequisites. |
| `POST` | `/enrollments` | Create an enrollment; restricted to advisor and admin tokens. |
| `PATCH` | `/enrollments/<int:enrollment_id>/grade` | Create or update an enrollment grade; restricted to advisor and admin tokens. |
| `DELETE` | `/enrollments/<int:enrollment_id>` | Delete an enrollment; restricted to advisor and admin tokens. |
| `GET` | `/students/<int:student_id>/profile` | Retrieve a student's identity and academic profile. |
| `GET` | `/students/<int:student_id>/academic-summary` | Summarize completed, active, and failed courses, completed credits, and GPA. |
| `GET` | `/students/<int:student_id>/available-courses` | List courses whose prerequisites the student satisfies and is not already taking or finished. |
| `POST` | `/students/<int:student_id>/course-recommendations` | Rank eligible courses using GPA and optional difficulty/count preferences. |
| `POST` | `/students/<int:student_id>/semester-plan` | Build a course plan within the student's requested or configured credit limit. |
| `POST` | `/students/<int:student_id>/risk-analysis` | Assess the academic risk of a supplied course selection. |

## AI agent and function tools

`ToolManager` registers the following nine functions. The descriptions below are the tools' actual `description` attributes in `app/tools/`.

- `get_student_profile` - Return the academic profile of a student, including name, department, year level, GPA, student number, email, and maximum weekly credits.
- `get_academic_summary` - Return a student's academic summary, including completed, active, and failed course counts, completed credits, and current GPA.
- `get_available_courses` - Return the courses a student has not completed or is not currently enrolled in and whose prerequisites the student has satisfied.
- `get_course_recommendations` - Return ranked course recommendations for a student based on their current GPA, available courses, and an optional preferred difficulty.
- `build_semester_plan` - Build a semester course plan for a student that fits within their weekly credit limit, optionally favoring a preferred difficulty.
- `analyze_academic_risk` - Analyze the academic risk of a specific set of courses for a student, based on their GPA, weekly credit limit, and course difficulty mix.
- `get_course_details` - Return the full details of a course, including its instructor and prerequisites.
- `search_courses` - Search the course catalog with optional filters for department, difficulty, credits, and instructor.
- `create_planned_enrollment` - Add a course to a student's semester plan with planned status, only after the user explicitly requests that specific enrollment.

### Illustrative chained scenario

The preceding live-verification commit does not store its live HTTP response, so this is a clearly labeled illustrative example based on the repository's tested semester-plan-plus-risk sequence.

Request:

```http
POST /agent/query
Content-Type: application/json
Authorization: Bearer <token>

{
  "student_id": 1,
  "message": "Build me a semester plan and tell me if it is risky."
}
```

Gemini can first inspect the student's profile, find eligible courses, build a credit-limited plan, and then evaluate that exact selection. The tested tool order is:

```text
get_student_profile
-> get_available_courses
-> build_semester_plan
-> analyze_academic_risk
```

The successful response therefore reports:

```json
{
  "tools_used": [
    "get_student_profile",
    "get_available_courses",
    "build_semester_plan",
    "analyze_academic_risk"
  ]
}
```

## Authentication

The current repository implements Register/Login/JWT authentication, so the earlier no-auth scope description does not match the checked-in application. Registration always creates a `student`-role user, creates its linked student profile with a generated student number and neutral default academic values, and never trusts a client-supplied role; login returns a JWT containing the user identity, role, and associated `student_id`. All six `/students/<int:student_id>/...` routes require a bearer token: a student may access only their own ID, while advisors and admins may access any student. The three enrollment mutation routes also require a token and permit only advisors or admins. `/agent/query` also requires a bearer token and applies the same access rule: a student may only query their own `student_id`, while advisors and admins may query any `student_id`. Only the course routes remain public.

## Student-managed data and official academic records

The application separates student planning preferences from official academic records. Students manage information needed to produce useful plans, while admins and advisors maintain data that represents verified academic outcomes.

### Student responsibilities

After registering and signing in, a student can:

- Update their department, year level, and maximum weekly credit limit.
- Browse courses for which they are currently eligible.
- Add eligible courses to their semester plan with `planned` status.
- List and remove their own planned courses.
- Use AI recommendations, semester-plan previews, and academic-risk analysis.

All student-managed changes are scoped to the `student_id` in the authenticated JWT. The application does not trust a `student_id` supplied in a request body, and students cannot modify another student's profile or plan.

### Admin and advisor responsibilities

Admins and advisors are responsible for verified institutional data, including:

- Recording official grades.
- Marking course attempts as completed or failed through the official grading process.
- Importing previous academic history.
- Verifying transferred courses and credits.
- Correcting official academic records when authorized evidence supports a change.

Students cannot directly edit grades, GPA, completed courses, or prerequisite history. Those values determine degree progress, course eligibility, prerequisite satisfaction, retake rules, and academic-risk results. Allowing self-service changes would let unverified data bypass academic policy. GPA is therefore derived from official graded enrollments, and completed or failed course history must be recorded or corrected by authorized staff.

### Workflow: new student with no previous academic history

1. Register and log in.
2. Open the Profile page and enter the department, year level, and weekly credit limit.
3. Browse eligible courses. With no completed-course history, courses requiring prerequisites remain unavailable.
4. Add eligible courses to My Plan or ask the AI to add a specific course for a specific semester.
5. Remove or revise planned courses as needed, then use recommendations, semester planning, and risk analysis to review the proposed workload.

Until the student receives an official grade, GPA is shown as unavailable and is not treated as a failing GPA in recommendations or risk analysis.

### Workflow: existing or transferred student

1. Register, log in, and complete the editable Profile fields.
2. Contact an admin or academic advisor before relying on course eligibility or recommendations.
3. Provide the institutionally required transcript or transfer-credit documentation.
4. The admin or advisor imports and verifies completed courses, failed attempts, transferred courses, credits, grades, and prerequisite history.
5. After the official records are updated, the student reviews eligible courses and manages their planned semester courses normally.

Until previous academic history is verified and entered, the system cannot use those courses to satisfy prerequisites or calculate an authoritative GPA, so recommendations may be incomplete.

## Setup

### Prerequisites

- Git.
- Docker with Docker Compose v2 (`docker compose`).
- A Gemini API key.
- Optional for running tests outside Docker: Python 3.13 and `pip`.
- Optional for generating a secret: OpenSSL.

### Clone and configure

```sh
git clone https://github.com/Shadi-Younis/smart-univercity-advisor-ai.git
cd smart-univercity-advisor-ai
cp .env.example .env
```

Fill in `.env` before starting:

- `GEMINI_API_KEY` must contain a real Google API key, normally a 39-character value beginning with `AIzaSy`; do not retain the placeholder.
- `GEMINI_MODEL` selects the Gemini model used by the agent.
- Generate a strong `JWT_SECRET` with `openssl rand -hex 32`.
- `DATABASE_URL` is for running Flask directly outside Docker Compose. Compose constructs its own connection URL from `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB`, which may also be set in `.env` to override their Compose defaults.

Start the application and PostgreSQL database with the single required command:

```sh
docker compose up
```

The API is exposed at `http://localhost:5000`, and PostgreSQL is exposed at `localhost:5432`.

### Run tests locally

Create and activate a virtual environment using the command appropriate for your shell, then install the pinned dependencies:

```sh
python -m venv .venv
pip install -r requirements.txt
```

Run the full unit-test suite with:

```sh
python -m unittest discover -s tests -v
```

## Docker setup

After creating `.env` from `.env.example` and setting a strong `JWT_SECRET`, build and start the complete stack:

```sh
docker compose up --build
```

Compose passes `JWT_SECRET` into Flask and builds its Docker-only database URL from `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB`.

## Running tests

```sh
python -m unittest discover -s tests -v
```

## Environment variables

Copy `.env.example` to `.env`; `.env` is ignored by Git. Required values are:

```env
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/smart_university_advisor
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.1-flash-lite
JWT_SECRET=generate_a_strong_random_secret
FLASK_ENV=development
PORT=5000
```

## Frontend

The React/Vite client provides registration, login, and an authenticated agent-chat interface. Its development server proxies `/agent` and `/auth` to Flask on port 5000. Build it with:

```sh
cd frontend
npm ci
npm run build
```

The chat page at `/chat` is only reachable while logged in (unauthenticated visitors are redirected to `/login`); it sends the authenticated user's own `student_id` from the JWT-backed session, with no manual student ID input, and attaches the token as `Authorization: Bearer <token>` on every `/agent/query` request. Signed-in users whose account has no linked `student_id` (e.g. some staff accounts) see a controlled message instead of the chat form.

## Known limitations

- Live Gemini execution requires a valid user-supplied Gemini credential; no real key is committed to this repository.
- Student, enrollment, and agent routes enforce JWT authorization; only the course routes are intentionally public.
- New registrations receive an `Undeclared`, first-year student profile with neutral defaults; no profile-edit endpoint is currently implemented.
- The Compose path constructs `DATABASE_URL` from PostgreSQL Compose variables rather than using the local-development value in `.env`.
