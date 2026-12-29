# Recruitment Management System

A backend API to manage the hiring process in one place.

This project is built in small steps. Right now it has the project setup and a health check.

## Problem statement

A company manages job openings, candidates, applications and interviews through spreadsheets and emails. This makes recruitment hard to track. They need one central system for the whole process.

## Features

- Health check API
- Interactive API docs (Swagger)

## Tech stack

| Tool | Used for |
|---|---|
| Python 3.12+ | Language |
| FastAPI | Web framework |
| Uvicorn | Runs the server |
| pydantic-settings | Reads `.env` |
| pytest, pytest-cov, httpx2 | Tests and coverage |
| Ruff | Lint and format |

## Project structure

```text
.
├── app/
│   ├── main.py            # Creates the app and connects routers
│   ├── core/
│   │   └── config.py      # Reads settings from .env
│   └── routers/
│       └── health.py      # Health check API
├── docs/
│   └── setup-guide.md     # Notes for starting any FastAPI project
├── tests/
│   ├── conftest.py        # Shared test setup
│   └── test_health.py     # Health check test
├── .env.example           # Sample settings
├── pyproject.toml         # Ruff and pytest settings
├── requirements.txt       # Packages to run the app
└── requirements-dev.txt   # Extra packages for tests and linting
```

### Where to find what

| I want to | Look in |
|---|---|
| Add or change an API endpoint | `app/routers/` |
| Add a setting | `app/core/config.py` and `.env.example` |
| Add a test | `tests/` |
| See how to start a new FastAPI project | `docs/setup-guide.md` |

## How a request flows

```text
GET /health -> app/main.py -> app/routers/health.py -> JSON response
```

## Setup

You need Python 3.12 or newer. Run these commands in the project folder.

### Windows (PowerShell)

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

### macOS and Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cp .env.example .env
```

## Environment variables

| Name | Required | Purpose |
|---|---|---|
| `APP_NAME` | Yes | Name shown in the API docs |

## Run the app

Activate the virtual environment first.

```bash
uvicorn app.main:app --reload
```

- API: http://127.0.0.1:8000
- Swagger docs: http://127.0.0.1:8000/docs

## Run the tests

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
| GET | `/health` | Check that the app is running |

## Current limitations

- There is no database yet.
- There is no login. All APIs are open, so do not deploy this app publicly.
