# Python + FastAPI setup guide

My notes for starting any Python + FastAPI project from scratch.

The Windows PowerShell commands were run with Python 3.14 and worked. macOS/Linux versions are marked "not tested here". If a command has only one version, it is the same on every system, but we ran it only on Windows.

## 1. Start a new project

Run these in order, starting from the folder where you keep your projects.

### Step 1: Check the Python version

Shows which Python is installed. We need 3.12 or newer.

```powershell
python --version
```

macOS/Linux (not tested here): `python3 --version`

### Step 2: Create the project folder

Makes an empty folder and moves into it. All later commands run from here.

```powershell
mkdir my-project
cd my-project
```

### Step 3: Create the virtual environment

Creates `.venv`, a private place for this project's packages, so projects do not share versions. It is like `node_modules`.

```powershell
python -m venv .venv
```

macOS/Linux (not tested here): `python3 -m venv .venv`

### Step 4: Activate it

Makes `python` and `pip` in this terminal use `.venv`. Do this in every new terminal.

```powershell
.venv\Scripts\Activate.ps1
```

macOS/Linux (not tested here): `source .venv/bin/activate`

### Step 5: Install the packages

Installs what the app needs to run.

```powershell
python -m pip install fastapi uvicorn pydantic-settings
```

Installs the tools we need only while developing.

```powershell
python -m pip install pytest pytest-cov httpx2 ruff
```

### Step 6: Write the requirements files

Lists every installed package with its exact version. We need it to know which versions to pin.

```powershell
python -m pip freeze
```

pip does not save packages to a file by itself, as `npm install` does. We write two files by hand:

- `requirements.txt`: packages the app needs to run, like `dependencies`.
- `requirements-dev.txt`: test and lint tools, like `devDependencies`.

Copy only the packages you installed yourself. pip installs their own dependencies for you.

`requirements.txt`

```text
fastapi==0.170.2
pydantic-settings==2.16.4
uvicorn==0.58.0
```

`requirements-dev.txt`

```text
-r requirements.txt

httpx2==2.18.4
pytest==9.2.0
pytest-cov==7.1.0
ruff==0.17.8
```

- `==` pins the exact version, so every computer gets the same one.
- `-r requirements.txt` includes the first file, so installing the dev file installs everything.
- There is no lock file here. The dependencies of our packages are not pinned.

### Step 7: Create the first files

Makes the folders for the code and the tests.

```powershell
mkdir app, tests
```

macOS/Linux (not tested here): `mkdir app tests`

Create these files in your editor.

`app/main.py`

```python
from fastapi import FastAPI

app = FastAPI()


@app.get("/health")
def check_health() -> dict[str, str]:
    return {"status": "ok"}
```

`tests/test_health.py`

```python
from fastapi.testclient import TestClient

from app.main import app


def test_health_returns_ok() -> None:
    response = TestClient(app).get("/health")

    assert response.status_code == 200
```

`pyproject.toml` holds tool settings. `pythonpath` lets the tests import `app`.

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
```

If you use Git, add a `.gitignore` with at least `.env`, `.venv` and `__pycache__/`.

### Step 8: Run the app

Starts the server and restarts it when the code changes. `app.main:app` means "the `app` variable in `app/main.py`".

```powershell
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/health and http://127.0.0.1:8000/docs. Press `Ctrl+C` to stop.

### Step 9: Add a database (only if the project needs one)

Installs the ORM, the PostgreSQL driver and the migration tool. Pin them in `requirements.txt` as in step 6.

```powershell
python -m pip install "sqlalchemy==2.0.*" "psycopg[binary]" alembic
```

- `2.0.*` means the newest 2.0 version.
- `[binary]` also installs the PostgreSQL client library, so nothing has to be compiled.

Creates the `alembic/` folder and `alembic.ini`. Migration files will live there.

```powershell
alembic init alembic
```

Then connect the parts:

1. Put `DATABASE_URL` in `.env`. Format: `postgresql+psycopg://USER:PASSWORD@HOST:PORT/DATABASE`
2. Create `app/core/database.py` with the engine, the session and a `Base` class for the tables.
3. In `alembic/env.py`, use the same engine and set `target_metadata = Base.metadata`. Alembic compares this with the database to write migrations.
4. Import every model file in `alembic/env.py`. Alembic cannot see a table that is never imported.

The commands are in section 4.

## 2. Packages

| Package | What it does | Node.js equivalent | When to install |
|---|---|---|---|
| `fastapi` | Web framework, with validation and API docs | Express / NestJS | Every project |
| `uvicorn` | Runs the server | `node server.js` + nodemon | Every project |
| `pydantic-settings` | Reads and checks settings from `.env` | dotenv + a Zod env check | Every project |
| `pydantic[email]` | Adds email validation (`EmailStr`) to Pydantic. Plain `pydantic` comes with FastAPI | `z.string().email()` in Zod | When you validate emails |
| `pwdlib[argon2]` | Hashes passwords | `argon2` / `bcrypt` | When users have passwords |
| `pyjwt` | Creates and checks login tokens (JWT) | `jsonwebtoken` | When users log in |
| `sqlalchemy` | ORM: work with tables as Python classes | Prisma / Sequelize | When using a database |
| `psycopg[binary]` | PostgreSQL driver | `pg` | When using a database |
| `alembic` | Database migrations | Prisma Migrate | When using a database |
| `pytest` | Runs tests | Vitest / Jest | Development only |
| `pytest-cov` | Shows how much code the tests cover | `jest --coverage` | Development only |
| `httpx2` | Needed by FastAPI's `TestClient` for API tests | Supertest | Development only |
| `ruff` | Lints and formats code | ESLint + Prettier | Development only |

## 3. Daily commands

Activate the virtual environment first.

| Command | What it does and why |
|---|---|
| `.venv\Scripts\Activate.ps1` | Turns on the virtual environment. macOS/Linux (not tested here): `source .venv/bin/activate` |
| `deactivate` | Leaves the virtual environment when you are done |
| `python -m pip install -r requirements-dev.txt` | Installs everything after cloning, or when the files change |
| `uvicorn app.main:app --reload` | Runs the server and restarts it on code changes |
| `pytest` | Runs all tests |
| `pytest tests/test_health.py::test_health_returns_ok` | Runs one test, which is faster while fixing it |
| `pytest --cov=app` | Runs all tests and shows coverage, to find untested code |
| `ruff check .` | Finds code problems |
| `ruff check --fix .` | Finds problems and fixes the simple ones |
| `ruff format .` | Formats the code |
| `ruff format --check .` | Checks the format without changing files |
| `python -m scripts.seed` | Runs `scripts/seed.py`. `-m` starts from the project folder, so the script can import `app`. Like `npm run seed` |
| `python -c "import secrets; print(secrets.token_urlsafe(48))"` | Prints a random secret for `.env`, for example to sign tokens. Like `crypto.randomBytes(48)` |
| `python -m pip check` | Checks that installed packages work together |

**Add a package**

1. `python -m pip install <name>` installs it.
2. `python -m pip freeze` shows its version.
3. Add `<name>==<version>` to the right requirements file.

Some packages have optional extras in square brackets, such as `"pydantic[email]"`. Use quotes around them in the terminal, and keep the brackets in the requirements file.

**Remove a package**

1. `python -m pip uninstall -y <name>` removes it. `-y` skips the "are you sure" question.
2. Delete its line from the requirements file.

pip does not remove the dependencies that came with it. They stay in `.venv` until you uninstall them too.

## 4. Database commands

These use a local PostgreSQL. `alembic` commands need the virtual environment.

**Start PostgreSQL**

The Windows installer sets it up as a service that starts with the computer. This shows if it is running.

```powershell
Get-Service *postgres*
```

macOS with Homebrew (not tested here): `brew services start postgresql@16`

Linux (not tested here): `sudo systemctl start postgresql`

**Create a database**

Makes an empty database. Make one for the app and one for the tests, so tests never touch real data. Add `-h` and `-p` if the host or port is different.

```powershell
createdb -U postgres my_app_dev
createdb -U postgres my_app_test
```

**Migrations**

| Command | What it does and why |
|---|---|
| `alembic revision --autogenerate -m "create notes table"` | Compares the models with the database and writes a migration file. Always read the file before applying it |
| `alembic upgrade head` | Applies all new migrations. Run it after creating one or pulling new code |
| `alembic downgrade -1` | Undoes the last migration. Dropping a table also deletes its data |
| `alembic current` | Shows which migration the database is on |
| `alembic history` | Lists all migrations |
| `alembic check` | Fails if a model changed but has no migration yet |

After creating a migration, run `ruff check --fix .` and `ruff format .`, because Alembic does not write it in our code style.

## 5. npm to Python

| npm | Python |
|---|---|
| `package.json` dependencies | `requirements.txt` |
| `package.json` devDependencies | `requirements-dev.txt` |
| `node_modules` | `.venv` |
| `npm install` | `python -m pip install -r requirements-dev.txt` |
| `npm install express` | `python -m pip install fastapi`, then add it to `requirements.txt` |
| `npm uninstall express` | `python -m pip uninstall fastapi`, then delete its line |
| `npm ls --all` | `python -m pip freeze` |
| `npm run dev` | `uvicorn app.main:app --reload` |
| `npm test` | `pytest` |
| `npx prisma migrate dev --create-only --name x` | `alembic revision --autogenerate -m "x"` |
| `npx prisma migrate deploy` | `alembic upgrade head` |
| `npx eslint .` | `ruff check .` |
| `npx prettier --write .` | `ruff format .` |

## 6. Common problems

### Tests show "Using `httpx` with `starlette.testclient` is deprecated"

**Why:** newer versions of FastAPI's test client use `httpx2`. Older guides still install `httpx`.

**Fix:**

```powershell
python -m pip uninstall -y httpx
python -m pip install httpx2
```

Then replace the `httpx` line in `requirements-dev.txt` with `httpx2` and its version.

### A test fails only sometimes

**Why:** our test created the current time twice. When the clock moved to the next second in between, the two values were different.

**Fix:** create the time once, save it in a variable, and use that variable in the request and in the check.

### Ruff puts `from alembic import ...` in the wrong import group

**Why:** the `alembic/` folder has the same name as the package, so Ruff thinks it is our own code.

**Fix:** add this to `pyproject.toml`:

```toml
[tool.ruff.lint.isort]
known-third-party = ["alembic"]
```
