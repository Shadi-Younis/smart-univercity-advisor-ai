# Seed accounts (temporary file — for merging into README.md)

This file is a staging document. The sections below are written to be pasted
into `README.md` as-is, then this file can be deleted.

Every value here was verified against a freshly rebuilt database
(`docker compose down -v && docker compose up -d --build`) by direct SQL query
and by real HTTP logins, not copied from an older document.

---

## Section 1 — paste under `## Setup` (suggested heading: `### Seed accounts`)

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

The hash is `$2b$12$SHzHzBVYT6g7Qf4pyXcIw...` — cost 12, matching the default
that `bcrypt.gensalt()` produces, so it validates through the normal
`bcrypt.checkpw` path in `AuthService.login` with no special handling.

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

---

## Section 2 — paste under `## Database`

Paste the blockquote at the end of the `## Database` section. The table beneath it
is optional detail — include it if the section has room, since it saves a reader
from cross-referencing `seed.sql`.

Background for whoever merges this: two options were considered for these four
rows — correct the grades so no rule is violated, or keep them and document them.
Keeping them was chosen, because correcting the grades would change the stored GPA
of `S2026002`, `S2026007`, and `S2026008`, contradicting the GPA figures published
in Section 1, and because the violations are what makes risk-analysis detection
demonstrable.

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

---

## Section 3 — ⚠️ متجاوَز، لا تنسخه

> **المشكلة التي يصفها هذا القسم صارت محلولة — لا تنقله إلى README.**
>
> صار المنفذ المنشور **5434** في `docker-compose.yml`، فلم يعد المضيف يحجب
> الحاوية. عبارة "Compose publishes the container on `5432`" أدناه صارت **خطأ**،
> وكذلك `localhost:5432` في الفقرة التالية.
>
> ما بقي مفيداً منه نُقل بالفعل إلى README تحت `### Run tests`: أمر تشغيل
> الاختبارات داخل شبكة Compose، وفحص مالك المنفذ عند ظهور
> `password authentication failed`. الخيار الثاني أدناه (`Stop-Service
> postgresql-x64-16`) **لم يُنقل عمداً** لأنه يوقف خدمة قد تخص مشروعاً آخر،
> ولم تعد هناك حاجة إليه.
>
> النص أدناه محفوظ كسجل للمشكلة الأصلية فقط.

Add this immediately after the "Docker-backed PostgreSQL regressions" block, whose
`POSTGRES_TEST_DATABASE_URL` points at `localhost:5432` and is exactly the command
this affects.

> **If the PostgreSQL regressions fail with `password authentication failed for
> user "advisor"`, the host's own PostgreSQL is answering instead of the
> container.** Compose publishes the container on `5432`, but a PostgreSQL
> service already installed on the host binds that port first, so
> `localhost:5432` reaches the host server — which has no `advisor` role. The
> Flask container is unaffected because it reaches the database over the Compose
> network as `db:5432`; only host-to-container connections break. Confirm with:
>
> ```powershell
> Get-NetTCPConnection -LocalPort 5432 -State Listen |
>   ForEach-Object { (Get-Process -Id $_.OwningProcess).ProcessName }
> Get-Service *postgresql* | Select-Object Name, Status, StartType
> ```
>
> Pick one fix:
>
> 1. **Run the tests inside the Compose network** (changes nothing on the host):
>
>    ```powershell
>    docker compose run --rm --no-deps -v "${PWD}:/src" -w /src `
>      -e RUN_POSTGRES_TESTS=1 `
>      -e POSTGRES_TEST_DATABASE_URL="postgresql://advisor:advisor_password@db:5432/smart_university_advisor" `
>      -e DATABASE_URL="postgresql://advisor:advisor_password@db:5432/smart_university_advisor" `
>      --entrypoint sh flask -c "python -m unittest discover -s tests"
>    ```
>
> 2. **Stop the host service for the session**, then restart the database
>    container so the port binds to it:
>
>    ```powershell
>    Stop-Service postgresql-x64-16    # repeat for any other version listed
>    docker compose restart db
>    ```
>
>    These services are usually `StartType Automatic`, so they return after a
>    reboot and the collision comes back.
>
> Option 1 is preferred: the host PostgreSQL may belong to another project.

---

## Section 4 — paste under `## Current limitations`

**One new bullet, added to the existing list.** Nothing in the current list needs
deleting.

Leave the existing bullet `- Live AI use requires a valid Gemini key and network
access.` exactly as it is. It is a correct statement of a requirement, and it
should **not** be reworded into "the AI feature is unavailable": the Gemini key in
the local `.env` was tested during this round and returned HTTP 200, and
`POST /agent/query` returned a real answer that invoked four tools.

```markdown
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
```

---

## Verification record

| Claim | How it was verified |
|---|---|
| Password is `Test1234!` | `bcrypt.checkpw(b"Test1234!", <seed hash>)` returned `True`; `Test1234`, `test1234!`, and `TEST1234!` all returned `False`, confirming case sensitivity. |
| Logins work | `POST /auth/login` returned `200` with a `token` and `student_id` for `adam`, `sara`, `lian`, and `maya.student`. A wrong password returned a clean `401` with the generic `Invalid email or password`. |
| GPA values are correct | Every stored `current_gpa` was compared in SQL against `ROUND(AVG(grade),2)` over completed enrollments; all 10 rows reported `MATCH`, and `current_gpa` now defaults to `NULL`. |
| Prerequisite violations | A single SQL join over enrollments and prerequisites returned exactly the four rows above — no more, no fewer. |
| Risk analysis handles them | All four returned `200` with a `... is missing prerequisites: ...` reason and the recommendation to remove ineligible courses. |
| Tests | 242 tests, `OK`, zero failures and zero skips, with `RUN_POSTGRES_TESTS=1` against the rebuilt database — run inside the Compose network per Section 3. |
| Hash was never modified | `git diff app/database/seed.sql` contains **0** added or removed lines holding a `$2b$12$` value. `seed.sql` has 13 hash occurrences but only **1** distinct hash, cost `$2b$12$`, and it verifies against `Test1234!`. |
| Schema constraint counts | `pg_constraint` reports **12** CHECK (all 12 named `chk_*`), **8** UNIQUE, **7** FOREIGN KEY, **7** PRIMARY KEY. The earlier figure of "8 CHECK" was the UNIQUE count. |
| Gemini works | A direct `generateContent` call on `gemini-3.1-flash-lite` returned HTTP 200, and `POST /agent/query` returned HTTP 200 with a real answer. The key was **not** revoked and was not replaced. |
| S2026001 enrollment mix | 4 passed **and 1 active** (`CS302`, semester 2026A) — not 4 passed alone. |
| Port 5432 collision | A host connection to `advisor@localhost:5432` fails with `password authentication failed`, while the same credentials succeed inside the container. `postgresql-x64-15` and `postgresql-x64-16` are both `Running`/`Automatic`, and one `postgres` host process holds `0.0.0.0:5432` and `:::5432`. |
| Planner ignores hours | `POST /students/1/semester-plan` with `max_credits=8` returned `total_credits=6`, `estimated_weekly_hours=14` (CS304 7h + CS305 7h) — the credit budget was respected. Passing `max_hours=8` was silently ignored and fell back to the student's 18-credit limit (45 hours). The tool schema exposes only `max_credits` and `preferred_difficulty`. |
| Risk threshold for hours | `student_service.analyze_risk` adds a workload reason only when `estimated_weekly_hours > 30`, so the 14-hour plan above was reported `Low` risk and was **not** flagged as exceeding the request. |
