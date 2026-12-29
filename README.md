# Recruitment Management System

A backend API to manage the hiring process in one place.

This project is built in small steps. Right now it has the project setup, a database connection, common error handling and a health check.

## Problem statement

A company manages job openings, candidates, applications and interviews through spreadsheets and emails. This makes recruitment hard to track. They need one central system for the whole process.

## Features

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
| pydantic-settings | Reads `.env` |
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
│   │   └── errors.py      # Custom errors and error handlers
│   ├── schemas/
│   │   └── common.py      # Shared shapes, such as the error response
│   └── routers/
│       └── health.py      # Health check API
├── alembic/
│   ├── env.py             # Connects Alembic to the app
│   ├── script.py.mako     # Template for new migrations
│   └── versions/          # Migration files
├── docs/
│   └── setup-guide.md     # Notes for starting any FastAPI project
├── tests/
│   ├── conftest.py        # Shared test setup
│   ├── test_database.py   # Database setup tests
│   ├── test_errors.py     # Error format tests
│   └── test_health.py     # Health check tests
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
| Add a setting | `app/core/config.py` and `.env.example` |
| Change the database connection | `app/core/database.py` |
| Add a custom error or change the error format | `app/core/errors.py` |
| See the migrations | `alembic/versions/` |
| Add a test | `tests/` |
| See how to start a new FastAPI project | `docs/setup-guide.md` |

## How a request flows

```text
GET /health -> app/main.py -> app/routers/health.py -> app/core/database.py -> PostgreSQL
```

If anything fails on the way, `app/core/errors.py` builds the error response.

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

### 3. Run the migrations

```bash
alembic upgrade head
```

## Environment variables

| Name | Required | Purpose |
|---|---|---|
| `APP_NAME` | Yes | Name shown in the API docs |
| `DATABASE_URL` | Yes | Database used by the app |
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

There are no tables yet, so there are no migration files yet.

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

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Check the app and database. Returns 503 if the database is down |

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
| 404 | Record or route not found |
| 405 | Wrong HTTP method for the route |
| 409 | Duplicate record, or an action not allowed in the current state |
| 422 | Invalid input |
| 500 | Unexpected error. The real error is only in the server log |
| 503 | The database is down |

## Current limitations

- The database has no tables yet. Job openings, candidates, applications and interviews come next.
- There is no login. All APIs are open, so do not deploy this app publicly.
