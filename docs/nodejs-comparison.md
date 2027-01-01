# How this project works, compared with Node.js

My notes for reading this project as a Node.js developer.

## 1. Where things are

| Node.js (Express) | This project |
|---|---|
| `package.json` | `requirements.txt`, `requirements-dev.txt` |
| `node_modules` | `.venv` |
| `server.js` / `app.js` | `app/main.py` |
| `app.listen(3000)` | `uvicorn app.main:app --reload` |
| `dotenv` + env check | `app/core/config.py` |
| `db.js` | `app/core/database.py` |
| `routes/` and `controllers/` | `app/routers/` (one place for both) |
| Zod schemas | `app/schemas/` |
| `services/` | `app/services/` |
| Prisma / Sequelize models | `app/models/` |
| `middleware/auth.js` | `app/core/guards.py` |
| `app.use((err, req, res, next) => ...)` | `app/core/errors.py` |
| Migrations folder | `alembic/versions/` |
| Jest + Supertest | `tests/` with pytest + `TestClient` |

## 2. What happens when the server starts

```text
uvicorn app.main:app
  -> app/main.py imports everything
       -> config.py     reads .env. A missing or weak setting stops the app here
       -> database.py   prepares the database connection
       -> routers/*     register their paths
  -> app = FastAPI(...)
  -> register_error_handlers(app)     like your final error middleware
  -> app.include_router(...)          like app.use("/api/v1/jobs", jobsRouter)
```

## 3. The four layers, using jobs

| Layer | File | Its only job |
|---|---|---|
| Router | `app/routers/jobs.py` | Take the request, call a service, return the result |
| Schema | `app/schemas/job.py` | Check what comes in, shape what goes out |
| Service | `app/services/job_service.py` | Rules and queries |
| Model | `app/models/job.py` | The table |

The same route in both:

```js
// Express
router.post("/", requireRole("hr"), validate(jobSchema), async (req, res) => {
  const job = await jobService.createJob(req.body);
  res.status(201).json(job);
});
```

```python
# FastAPI
@router.post(
    "", response_model=JobResponse, status_code=status.HTTP_201_CREATED, dependencies=HR_ONLY
)
def create_job(data: JobCreate, db: DbSession) -> Job:
    return job_service.create_job(db, data)
```

**The biggest difference:** in Express you read things from `req`. In FastAPI you write what you need as parameters, and FastAPI fills them in:

- `data: JobCreate` gives you the checked body.
- `db: DbSession` gives you a database session, which closes after the request.
- `user: CurrentUser` gives you the logged-in user, or returns 401.

## 4. A public request: a candidate applies

`POST /api/v1/jobs/1/apply`

```text
1. app/core/guards.py                    APPLY_LIMIT: over 10 in an hour?      -> 429
2. app/schemas/application.py            ApplyRequest checks the body          -> 422
3. app/routers/jobs.py                   apply_for_job() calls the service
4. app/services/application_service.py   apply_for_job()
     a. job_service: get_open_job_for_change()   missing 404, closed 409
     b. get_or_add_candidate()           finds the email, or adds a candidate
     c. save_application()               already applied? 409
                                         adds the application and first history row
                                         one commit saves everything together
5. app/routers/jobs.py                   ApplyResponse: only 4 safe fields     -> 201
```

## 5. A protected request: an interviewer gives feedback

`POST /api/v1/interviews/1/feedback`

```text
1. app/core/guards.py
     a. get_logged_in_user()             checks the token and loads the user   -> 401
                                         over 120 requests in a minute?        -> 429
     b. get_current_user()               temporary password not changed?       -> 403
2. app/schemas/interview.py              InterviewFeedback checks the body     -> 422
3. app/routers/interviews.py             add_feedback() calls the service
4. app/services/interview_service.py     add_feedback()
     a. get_interview_for_user()         not your interview?                   -> 404
     b. check_is_scheduled()             already completed or cancelled?       -> 409
     c. saves the feedback, status becomes completed, commit                   -> 200
```

**Guards check who you are. Services check what you may do with this record.**

## 6. How errors work

```python
raise ConflictError("DUPLICATE_EMAIL", "...")    # like: throw new ConflictError(...)
```

A service only raises the error. `app/core/errors.py` catches it and sends the JSON. That is why you see no `try/catch` in the routers.

## 7. How login works

1. **Login:** checks the password and returns an access token (15 minutes) and a refresh token (7 days).
2. **Each request:** the access token is checked, then the user is loaded from the database. So disabling a user works at once.
3. **Refresh:** swaps the refresh token for new tokens. Each one works once.
4. **Password change:** raises `token_version`, which stops all old access tokens.

## 8. How tests work

| Jest | pytest |
|---|---|
| `beforeEach` | A fixture in `tests/conftest.py` |
| `expect(x).toBe(y)` | `assert x == y` |
| `test.each` | `@pytest.mark.parametrize` |
| `request(app).get("/jobs")` | `client.get("/api/v1/jobs")` |

Each test starts with empty tables in a separate test database.

## 9. Differences that surprise Node.js developers

- **No `await` here:** FastAPI runs `def` routes in several threads, so waiting for the database does not stop other requests.
- **Types do real work:** TypeScript types disappear when the code runs. FastAPI uses Python types to check the input.
- **Saving:** changing `job.title = "..."` is enough, then `db.commit()` saves it. There is no `update()` call.
- **Free docs:** `/docs` is built from your code.

## 10. The best order to read the code

1. `app/main.py`
2. `app/routers/jobs.py`, then the job schema, service and model
3. `tests/test_jobs.py`, to see the rules as examples
4. `app/services/application_service.py`, for transactions
5. `app/core/guards.py`, then `app/services/auth_service.py`

**Good practice:** add a small field yourself, such as `salary_range` on jobs. You will touch the model, a migration, the schemas and a test.
