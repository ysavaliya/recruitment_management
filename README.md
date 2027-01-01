# Recruitment Management System

A backend API to manage the hiring process in one place.

It covers the full process: create a job, receive applications, review candidates, run interviews and record the final result.

> **This is a learning project.** It was built to practise Python and FastAPI, and it will not be put online. For this reason, we chose not to build resume file upload and emails. See [Left out on purpose](#left-out-on-purpose).

## Problem statement

A company manages job openings, candidates, applications and interviews through spreadsheets and emails. This makes recruitment hard to track. They need one central system for the whole process.

## Our solution

One API that keeps all recruitment data in one database:

- HR creates jobs, and candidates apply with a resume link.
- HR moves each application through clear steps, from `applied` to `selected` or `rejected`.
- The system checks the rules. For example, it blocks a second application for the same job, and two interviews at the same time for one person.
- Every status change is saved, so the full history of an application is always available.

## Features

- Create, view, update and close job openings
- Search and filter jobs, with pagination
- Add, view, update and search candidates
- Candidates can apply for a job, and HR can add applications
- One candidate can apply for a job only once
- Change the status of an application and see its full history
- Schedule, reschedule and cancel interviews, and add feedback
- Track applications by job and by candidate, with a summary for each job
- Staff can sign up, log in, log out and change their password
- A script creates the first admin
- Admins approve and disable users, change roles and reset passwords
- Each role can use only the APIs it needs, and interviewers see only their own interviews
- Login is blocked for 15 minutes after 5 wrong passwords, and the number of requests is limited
- Health check API that also checks the database
- PostgreSQL connection and migrations
- One error format for every API
- Tests that run on a separate test database
- Interactive API docs (Swagger)

## Tech stack

| Tool | Used for |
|---|---|
| Python 3.12+ | Language |
| FastAPI | Web framework |
| Uvicorn | Runs the server |
| PostgreSQL | Database |
| SQLAlchemy 2.0 and psycopg 3 | ORM and database driver |
| Alembic | Database migrations |
| Pydantic v2 (with email support) | Validation |
| pydantic-settings | Reads `.env` |
| pwdlib with Argon2 | Password hashing |
| PyJWT | Access tokens |
| pytest, pytest-cov, httpx2 | Tests and coverage |
| Ruff | Lint and format |

## Project structure

```text
.
├── app/
│   ├── main.py            # Creates the app and connects routers
│   ├── core/
│   │   ├── config.py      # Reads settings from .env
│   │   ├── database.py    # Database connection and session
│   │   ├── errors.py      # Custom errors and error handlers
│   │   ├── guards.py      # Checks login and roles
│   │   ├── rate_limit.py  # Counts requests and stops too many
│   │   └── security.py    # Password hashing and tokens
│   ├── models/
│   │   ├── application.py # The applications and application_history tables
│   │   ├── candidate.py   # The candidates table
│   │   ├── interview.py   # The interviews table
│   │   ├── job.py         # The jobs table
│   │   └── user.py        # Tables for staff accounts and login
│   ├── schemas/
│   │   ├── application.py # Application request and response shapes
│   │   ├── auth.py        # Signup, login and password shapes
│   │   ├── candidate.py   # Candidate request and response shapes
│   │   ├── common.py      # Shared shapes: errors, pagination, skills
│   │   ├── interview.py   # Interview request and response shapes
│   │   ├── job.py         # Job request and response shapes
│   │   └── user.py        # User request and response shapes
│   ├── services/
│   │   ├── application_service.py # Application rules and queries
│   │   ├── auth_service.py        # Login, tokens and password rules
│   │   ├── candidate_service.py   # Candidate rules and queries
│   │   ├── interview_service.py   # Interview rules and queries
│   │   ├── job_service.py         # Job rules and queries
│   │   ├── login_attempt_service.py  # Login block rules
│   │   └── user_service.py        # User account rules and queries
│   └── routers/
│       ├── applications.py # Application APIs for HR
│       ├── auth.py        # Signup, login and account APIs
│       ├── candidates.py  # Candidate APIs
│       ├── health.py      # Health check API
│       ├── interviews.py  # APIs for one interview
│       ├── jobs.py        # Job APIs and the public apply API
│       └── users.py       # User management APIs for admins
├── alembic/
│   ├── env.py             # Connects Alembic to the app
│   ├── script.py.mako     # Template for new migrations
│   └── versions/          # Migration files
├── docs/
│   ├── nodejs-comparison.md  # The project compared with Node.js
│   └── setup-guide.md     # Notes for starting any FastAPI project
├── scripts/
│   ├── create_admin.py    # Creates an admin account
│   └── seed.py            # Adds sample data
├── tests/
│   ├── conftest.py        # Shared test setup
│   ├── helpers.py         # Helpers shared by the tests
│   ├── test_applications.py # Application tests
│   ├── test_application_status.py # Status and history tests
│   ├── test_candidates.py # Candidate tests
│   ├── test_database.py   # Database setup tests
│   ├── test_errors.py     # Error format tests
│   ├── test_full_flow.py  # The whole process in one test
│   ├── test_health.py     # Health check tests
│   ├── test_interviews.py # Interview tests
│   ├── test_jobs.py       # Job tests
│   ├── test_limits.py     # Login block and rate limit tests
│   ├── test_login.py      # Login, token and password tests
│   ├── test_permissions.py  # Tests for who can use each API
│   ├── test_seed.py       # Sample data test
│   ├── test_signup.py     # Signup and create_admin tests
│   ├── test_tracking.py   # Tests for tracking by job and candidate
│   └── test_users.py      # User management tests
├── .env.example           # Sample settings
├── alembic.ini            # Alembic settings
├── docker-compose.yml     # PostgreSQL in Docker
├── pyproject.toml         # Ruff and pytest settings
├── requirements.txt       # Packages to run the app
└── requirements-dev.txt   # Extra packages for tests and linting
```

### Where to find what

| I want to | Look in |
|---|---|
| Add or change an API endpoint | `app/routers/` |
| Change a business rule or a query | `app/services/` |
| Change input validation or a response | `app/schemas/` |
| Change who can use an API | `app/core/guards.py` |
| Change a table | `app/models/`, then create a migration |
| Add a setting | `app/core/config.py` and `.env.example` |
| Change the database connection | `app/core/database.py` |
| Add a custom error or change the error format | `app/core/errors.py` |
| See the migrations | `alembic/versions/` |
| Change the sample data | `scripts/seed.py` |
| Add a test | `tests/` |
| See how to start a new FastAPI project | `docs/setup-guide.md` |

## How a request flows

Coming from Node.js? [docs/nodejs-comparison.md](docs/nodejs-comparison.md) explains the whole project compared with Express.

```text
Request -> router -> schema validates -> service -> model -> PostgreSQL
```

For example, `POST /api/v1/jobs`:

1. `app/routers/jobs.py` receives the request.
2. `JobCreate` in `app/schemas/job.py` checks the input.
3. `create_job` in `app/services/job_service.py` applies the rules and saves the job.
4. `Job` in `app/models/job.py` maps the data to the `jobs` table.
5. `JobResponse` in `app/schemas/job.py` shapes the response.

If anything fails on the way, `app/core/errors.py` builds the error response.

## Database tables

**jobs**

| Column | Type | Notes |
|---|---|---|
| `id` | integer | Primary key |
| `title`, `department`, `location` | text | |
| `description` | text | |
| `required_skills` | list of text | |
| `min_experience_years` | decimal | 0 to 60, with one decimal place |
| `status` | text | `open` or `closed` |
| `created_at`, `updated_at` | time with timezone | UTC |

**candidates**

| Column | Type | Notes |
|---|---|---|
| `id` | integer | Primary key |
| `name`, `education` | text | |
| `email` | text | Unique, saved in lowercase |
| `phone` | text | Saved without spaces and dashes |
| `experience_years` | decimal | 0 to 60, with one decimal place |
| `skills` | list of text | |
| `resume_url`, `resume_summary` | text | Optional |
| `created_at`, `updated_at` | time with timezone | UTC |

**applications**

| Column | Type | Notes |
|---|---|---|
| `id` | integer | Primary key |
| `job_id` | integer | Links to `jobs` |
| `candidate_id` | integer | Links to `candidates` |
| `status` | text | `applied`, `under_review`, `shortlisted`, `rejected` or `selected` |
| `resume_url` | text | Optional. The resume sent for this job |
| `created_at`, `updated_at` | time with timezone | UTC |

`job_id` and `candidate_id` are unique together.

**application_history**

| Column | Type | Notes |
|---|---|---|
| `id` | integer | Primary key |
| `application_id` | integer | Links to `applications` |
| `from_status` | text | Empty for the first row |
| `to_status` | text | |
| `note` | text | Optional |
| `created_at` | time with timezone | UTC |

**interviews**

| Column | Type | Notes |
|---|---|---|
| `id` | integer | Primary key |
| `application_id` | integer | Links to `applications` |
| `round_name` | text | |
| `scheduled_at` | time with timezone | UTC |
| `duration_minutes` | integer | 5 to 480. Default 60 |
| `interviewer_name`, `interviewer_email` | text | |
| `status` | text | `scheduled`, `completed` or `cancelled` |
| `feedback` | text | Optional |
| `created_at`, `updated_at` | time with timezone | UTC |

**users**

| Column | Type | Notes |
|---|---|---|
| `id` | integer | Primary key |
| `name` | text | |
| `email` | text | Unique, saved in lowercase |
| `password_hash` | text | Argon2 hash. The password itself is never saved |
| `role` | text | `admin`, `hr` or `interviewer`. Empty until an admin approves the user |
| `status` | text | `pending`, `active` or `disabled` |
| `must_change_password` | true or false | For temporary passwords |
| `token_version` | integer | Raised to stop all old access tokens |
| `created_at`, `updated_at` | time with timezone | UTC |

Users are staff. Candidates do not have accounts.

**refresh_tokens**

| Column | Type | Notes |
|---|---|---|
| `id` | integer | Primary key |
| `user_id` | integer | Links to `users` |
| `token_hash` | text | Unique. The token itself is never saved |
| `expires_at` | time with timezone | UTC |
| `used_at` | time with timezone | Set when the token is swapped for a new one |
| `created_at` | time with timezone | UTC |

**login_attempts**

| Column | Type | Notes |
|---|---|---|
| `id` | integer | Primary key |
| `email` | text | Unique |
| `failed_count` | integer | Failed logins in a row |
| `last_failed_at` | time with timezone | UTC |
| `locked_until` | time with timezone | Empty if login is not blocked |
| `created_at`, `updated_at` | time with timezone | UTC |

How they connect:

```text
jobs       1 ──── many  applications
candidates 1 ──── many  applications
applications 1 ── many  application_history
applications 1 ── many  interviews
users      1 ──── many  refresh_tokens
login_attempts          not linked, because the email may not have an account
```

## Setup

You need Python 3.12 or newer, and PostgreSQL (installed locally or in Docker). Run these commands in the project folder.

### 1. Install the packages

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

If PowerShell blocks the activate script, run this once in the same window and try again:

```powershell
Set-ExecutionPolicy -Scope Process RemoteSigned
```

**macOS and Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cp .env.example .env
```

### 2. Create the databases

We use two databases: `recruitment_dev` for the app and `recruitment_test` for the tests. Choose one option.

**Option A: local PostgreSQL**

```bash
createdb -U postgres recruitment_dev
createdb -U postgres recruitment_test
```

Each command asks for your PostgreSQL password. If `createdb` is not found on Windows, add `C:\Program Files\PostgreSQL\16\bin` to your PATH (change `16` to your version).

Then open `.env` and put your own user and password in both database URLs. If the password has special characters, encode them. For example, `@` becomes `%40`.

**Option B: Docker**

```bash
docker compose up -d
docker compose exec db createdb -U postgres recruitment_test
```

The first command also creates `recruitment_dev`. The URLs in `.env.example` already match this setup. If a local PostgreSQL is running, stop it first, because both use port 5432.

### 3. Set the secret key

This prints a long random value. Put it in `.env` as `JWT_SECRET_KEY`. The app does not start without it.

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Never commit or share this value. If you change it, everyone must log in again.

### 4. Run the migrations

```bash
alembic upgrade head
```

## Environment variables

| Name | Required | Purpose |
|---|---|---|
| `APP_NAME` | Yes | Name shown in the API docs |
| `DATABASE_URL` | Yes | Database used by the app |
| `JWT_SECRET_KEY` | Yes | Signs the access tokens. At least 32 characters |
| `ACCESS_TOKEN_MINUTES` | No | How long an access token works. Default 15 |
| `REFRESH_TOKEN_DAYS` | No | How long a refresh token works. Default 7 |
| `MAX_FAILED_LOGINS` | No | Failed logins before an email is blocked. Default 5 |
| `LOGIN_BLOCK_MINUTES` | No | How long the block lasts. Default 15 |
| `LOGIN_LIMIT_PER_MINUTE` | No | Default 10 for one IP address |
| `SIGNUP_LIMIT_PER_HOUR` | No | Default 5 for one IP address |
| `REFRESH_LIMIT_PER_MINUTE` | No | Default 30 for one IP address |
| `APPLY_LIMIT_PER_HOUR` | No | Default 10 for one IP address |
| `PUBLIC_JOBS_LIMIT_PER_MINUTE` | No | Default 60 for one IP address |
| `USER_LIMIT_PER_MINUTE` | No | Default 120 for one logged-in user |
| `TEST_DATABASE_URL` | Only for tests | Database used by `pytest`. Its name must end with `_test` |

## Run the app

Activate the virtual environment first.

```bash
uvicorn app.main:app --reload
```

- API: http://127.0.0.1:8000
- Swagger docs: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health

## Migrations

```bash
alembic upgrade head     # Apply all migrations
alembic current          # Show the current migration
```

After changing a model, create a new migration and read it before applying it:

```bash
alembic revision --autogenerate -m "describe the change"
```

## Create the first admin

```bash
python -m scripts.create_admin
```

It asks for a name, email and password. The password is hidden while you type. There is no default admin and no default password.

## Add sample data

```bash
python -m scripts.seed
```

This adds 3 jobs, 3 candidates, 5 applications and 2 interviews to the database in `DATABASE_URL`. It adds only what is missing, so you can run it again without creating duplicates.

## Run the tests

PostgreSQL must be running. The tests apply the migrations to the test database by themselves.

```bash
pytest
pytest --cov=app
```

## Check the code style

```bash
ruff check .
ruff format .
```

## API list

| Method | Path | Who | Purpose |
|---|---|---|---|
| GET | `/health` | Public | Check the app and database. Returns 503 if the database is down |
| POST | `/api/v1/auth/signup` | Public | Ask for a staff account |
| POST | `/api/v1/auth/login` | Public | Get an access token and a refresh token |
| POST | `/api/v1/auth/refresh` | Public | Swap a refresh token for new tokens |
| POST | `/api/v1/auth/logout` | Public | End this session |
| GET | `/api/v1/auth/me` | Logged in | View my account |
| POST | `/api/v1/auth/change-password` | Logged in | Change my password |
| GET | `/api/v1/users` | Admin | List users, newest first |
| GET | `/api/v1/users/{user_id}` | Admin | View a user |
| PATCH | `/api/v1/users/{user_id}` | Admin | Approve, disable or change the role |
| POST | `/api/v1/users/{user_id}/reset-password` | Admin | Set a temporary password |
| POST | `/api/v1/jobs` | HR | Create a job. It starts as `open` |
| GET | `/api/v1/jobs` | Public (open jobs), HR | List jobs, newest first |
| GET | `/api/v1/jobs/{job_id}` | Public (open jobs), HR | View a job |
| PATCH | `/api/v1/jobs/{job_id}` | HR | Update only the fields you send |
| POST | `/api/v1/jobs/{job_id}/close` | HR | Close a job |
| GET | `/api/v1/jobs/{job_id}/applications` | HR | Applications for a job, newest first |
| GET | `/api/v1/jobs/{job_id}/summary` | HR | Number of applications in each status |
| POST | `/api/v1/candidates` | HR | Add a candidate |
| GET | `/api/v1/candidates` | HR | List candidates, newest first |
| GET | `/api/v1/candidates/{candidate_id}` | HR | View a candidate |
| PATCH | `/api/v1/candidates/{candidate_id}` | HR | Update only the fields you send |
| GET | `/api/v1/candidates/{candidate_id}/applications` | HR | All applications of a candidate, newest first |
| POST | `/api/v1/jobs/{job_id}/apply` | Public | A candidate applies for a job |
| POST | `/api/v1/applications` | HR | HR adds an application for an existing candidate |
| GET | `/api/v1/applications` | HR | List applications, newest first |
| GET | `/api/v1/applications/{application_id}` | HR, interviewer (own) | View an application with its job and candidate |
| PATCH | `/api/v1/applications/{application_id}/status` | HR | Change the status, with an optional note |
| GET | `/api/v1/applications/{application_id}/history` | HR | Status history, oldest first |
| POST | `/api/v1/applications/{application_id}/interviews` | HR | Schedule an interview |
| GET | `/api/v1/applications/{application_id}/interviews` | HR | Interviews of an application, earliest first |
| GET | `/api/v1/interviews/mine` | Logged in | My interviews, latest first |
| GET | `/api/v1/interviews/{interview_id}` | HR, interviewer (own) | View an interview |
| PATCH | `/api/v1/interviews/{interview_id}` | HR | Update or reschedule |
| POST | `/api/v1/interviews/{interview_id}/cancel` | HR | Cancel an interview |
| POST | `/api/v1/interviews/{interview_id}/feedback` | HR, interviewer (own) | Add feedback |

**Who:** an admin can also do everything HR can do. "Own" means the interviewer email of the interview is the user's email.

A closed job cannot be edited, closed again or receive new applications. Jobs cannot be deleted.

Two candidates cannot have the same email. Send `null` to clear `resume_url` or `resume_summary`.

Experience is a number in years. For example, 2 years 6 months is `2.5`, and 2 years 3 months is `2.3` (rounded). Text such as `2+` is not accepted.

`GET /api/v1/jobs` accepts:

| Parameter | Meaning |
|---|---|
| `status` | `open` or `closed` |
| `department`, `location` | Full match, ignoring upper and lower case |
| `search` | Part of the title, ignoring upper and lower case |
| `page`, `limit` | Default 1 and 20. The highest `limit` is 100 |

`GET /api/v1/candidates` accepts:

| Parameter | Meaning |
|---|---|
| `search` | Part of the name, email or phone |
| `skill` | One full skill name, ignoring upper and lower case |
| `min_experience` | At least this many years, such as `2` or `2.5` |
| `page`, `limit` | Same as for jobs |

`GET /api/v1/applications` accepts:

| Parameter | Meaning |
|---|---|
| `status` | One application status |
| `job_id`, `candidate_id` | Only applications of this job or candidate |
| `page`, `limit` | Same as for jobs |

`GET /api/v1/jobs/{job_id}/applications` accepts `status`, `page` and `limit`.

`GET /api/v1/jobs/{job_id}/summary` returns every status, including the ones with zero:

```json
{
  "job_id": 1,
  "total": 3,
  "by_status": {
    "applied": 2,
    "under_review": 0,
    "shortlisted": 1,
    "rejected": 0,
    "selected": 0
  }
}
```

### How signup works

- A new user is `pending` and has no role. It cannot log in until an admin approves it.
- The password must have 12 to 128 characters.
- The response is always the same, even if the email is already used. This stops strangers from finding out who has an account.

### How admins manage users

| To do this | Send to `PATCH /api/v1/users/{user_id}` |
|---|---|
| Approve a user | `{"role": "hr", "status": "active"}` |
| Change the role | `{"role": "interviewer"}` |
| Disable a user | `{"status": "disabled"}` |

- **Before you approve a user, ask that person if they signed up.** The app cannot check who owns an email.
- Disabling a user ends all their sessions.
- Admins cannot change their own role or status, so there is always one active admin.
- If a user forgets the password, an admin sets a temporary one. The user can only view the account and change the password until it is changed.

### Who can see what

- Without login, people see only open jobs and can apply. A closed job returns 404.
- An interviewer sees only their own interviews, and can add feedback to them.
- An interviewer can view an application while they have an interview in it that is not cancelled.
- Any other application or interview returns 404 for an interviewer, so they cannot find out that it exists.
- If HR changes the interviewer, the old interviewer loses access at once.
- The interviewer's account must use the same email as the interview.

### How login works

1. `POST /auth/login` returns an access token (15 minutes) and a refresh token (7 days).
2. Send the access token with each request: `Authorization: Bearer <access_token>`. In `/docs`, click **Authorize** and paste it.
3. When it expires, send the refresh token to `POST /auth/refresh` to get new tokens.

- Each refresh token works once. If it is used again, all sessions of that user end, because someone may have copied it. A frontend must send only one refresh request at a time.
- Changing the password ends all sessions.
- Logout stops the refresh token. The access token still works until it expires, at most 15 minutes.
- A failed login always gives the same message.

### Limits

**Wrong passwords**

- After 5 failed logins for one email, login is blocked for that email for 15 minutes, even with the correct password.
- Unknown emails are blocked in the same way, so the response does not show who has an account.
- Wrong current passwords in `POST /auth/change-password` count too.
- A successful login or password change resets the count. Failures older than 15 minutes do not count.
- The block is saved in the database, so a restart does not remove it.

**Number of requests**

| API | Limit |
|---|---|
| Login | 10 per minute for one IP address |
| Signup | 5 per hour for one IP address |
| Refresh | 30 per minute for one IP address |
| Apply for a job | 10 per hour for one IP address |
| View jobs without login | 60 per minute for one IP address |
| Everything with login | 120 per minute for one user |

A blocked request returns 429. The `Retry-After` header says how many seconds to wait. You can change the limits in `.env`.

### How the public apply API works

- `resume_url` is required.
- New email: the candidate, the application and its first history row are saved together. If one fails, nothing is saved.
- Known email: the existing candidate is used and the profile does not change. The new resume link is saved only on the application.
- The response has only the application id, job title, status and applied time.

### Interview rules

- An interview can be scheduled only for a `shortlisted` application.
- `scheduled_at` must be in the future and have a timezone, such as `2027-01-15T10:00:00+05:30`.
- `duration_minutes` is optional. The default is 60.
- An interviewer cannot have two `scheduled` interviews that overlap. The email identifies the interviewer.
- A candidate cannot have two `scheduled` interviews that overlap, even for different jobs. To change the interviewer, update the existing interview.
- An interview can start exactly when another one ends.
- Only a `scheduled` interview can be updated, cancelled or given feedback.
- Adding feedback makes the interview `completed`. It does not change the application status.

`GET /api/v1/interviews/mine` accepts `status`, `page` and `limit`.

`GET /api/v1/users` accepts `status`, `role`, `search` (part of the name or email), `page` and `limit`.

You can try every API at http://127.0.0.1:8000/docs.

## Application status flow

```text
applied ──> under_review ──> shortlisted ──> selected
   │              │               │
   └──────────────┴───────────────┴──> rejected
```

- `selected` and `rejected` are final.
- Any other move returns 409.
- When an application becomes `selected` or `rejected`, its `scheduled` interviews are cancelled.
- Every change is saved in the history, together with the note.
- Applications of a closed job can still move forward.

The allowed moves are in `ALLOWED_STATUS_CHANGES` in `app/services/application_service.py`.

## Error format

Every error has the same shape:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Invalid input.",
    "details": [{ "field": "name", "message": "Field required" }]
  }
}
```

`details` is empty for all errors except invalid input.

| Status | When |
|---|---|
| 401 | Not logged in, a wrong or expired token, or wrong login details |
| 403 | The role is not allowed to do this, or a temporary password must be changed first |
| 404 | Record or route not found |
| 405 | Wrong HTTP method for the route |
| 409 | Duplicate record, or an action not allowed in the current state |
| 422 | Invalid input |
| 429 | Too many requests, or too many wrong passwords for this email |
| 500 | Unexpected error. The real error is only in the server log |
| 503 | The database is down |

## Current limitations and what comes next

**Limitations**

- Request limits are kept in memory. They reset when the server restarts, and work for one server process only. With `--workers 4`, each worker counts separately.
- People who share one IP address, such as an office, also share its limits.
- If a proxy such as Nginx runs on another machine, start Uvicorn with `--forwarded-allow-ips` and the address of the proxy. Otherwise everyone seems to have the same IP address.
- Someone who knows a staff email can block its login for 15 minutes by sending wrong passwords.
- There is no "forgot password" email, because the app sends no emails.

### Left out on purpose

This is a learning project and will not go live, so we kept these parts simple:

| Not built | What we do instead |
|---|---|
| Resume file upload | We store a link to the resume and a short summary. Each application also keeps the link that was sent with it |
| Emails and calendar invites | HR sees every status and interview through the API. Nobody is notified automatically |

**What comes next**

- A frontend

## Before going live

We do not plan to put this project online. If someone does, they should do this first:

- Use HTTPS. Without it, others on the network can read passwords and tokens.
- Create a new `JWT_SECRET_KEY` for the server. Do not reuse the one from your computer.
- Use a strong database password, not the one from `docker-compose.yml`.
- Run one server process, without `--reload`.
- `/docs` is public. It shows the list of APIs, but not the data.
