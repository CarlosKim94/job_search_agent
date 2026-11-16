# Personal AI Job Search Agent

Minimal backend and frontend scaffold. The application will help a job seeker
find listings and review explainable recommendations; it will not apply to jobs
or contact employers automatically.

## Run the checks

Backend (Python 3.13):

```sh
uv sync --project backend
uv run --project backend python -m unittest discover -s backend/tests
```

Frontend (Node.js 24):

```sh
npm ci --prefix frontend
npm test --prefix frontend
npm run build --prefix frontend
```

To start the frontend development server, run `npm run dev --prefix frontend`.

## Backend API

From the repository root, create a local settings file once, then start the API:

```sh
cp backend/.env.example backend/.env
uv run --project backend --env-file backend/.env python -m backend.app.main
```

The API listens at `http://127.0.0.1:8000` by default. `backend/.env.example`
sets `API_HOST` and `API_PORT`; change the values in your ignored local copy as
needed. The `GET /health` endpoint returns `{"status":"healthy"}` when the application
health component is healthy, and HTTP 503 with `{"detail":"Service unavailable"}`
when that component reports an unhealthy state. The initial health component
does not probe external services.

## Local PostgreSQL

The Compose file starts only PostgreSQL 18. From the repository root, create a
local environment file, replace the empty password with a local development
password, then start the database:

```sh
cp .env.example .env
docker compose up -d db
```

Compose requires `POSTGRES_PASSWORD` to be set. `.env.example` contains no
password; set one only in the ignored `.env` file. The database is available on
`localhost` at `POSTGRES_PORT` (5432 by default). `POSTGRES_DB` and
`POSTGRES_USER` default to `job_search_agent`.

Stop and restart the database without removing its data:

```sh
docker compose stop db
docker compose start db
```

The named `postgres_data` volume keeps data when the container stops or is
recreated. `docker compose down` removes the container and network but preserves
the volume. PostgreSQL 18 stores its versioned data directory under
`/var/lib/postgresql`, so the Compose volume is mounted at that parent path.

Back up and restore the current database with:

```sh
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > db-backup.sql
cat db-backup.sql | docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"'
```

Keep database backups private; `db-backup.sql` is ignored by Git. To permanently
remove the local database and its saved data, run:

```sh
docker compose down -v
```

This deletes the named volume. Back up any data you need before running it.

## Database schema migrations

The initial PostgreSQL schema is documented in [`_docs/database-schema.md`](_docs/database-schema.md) and managed with Alembic revisions under `backend/migrations/`. The migration command reads `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD` from the root `.env` file. Create that file from `.env.example` and set a local password before applying a migration.

Apply all pending revisions with:

```sh
uv run --project backend --env-file .env alembic -c backend/alembic.ini upgrade head
```

The command can be run again safely; Alembic records the current revision in `alembic_version` and does not recreate already-applied tables. For a first application or a migration test, use an empty disposable PostgreSQL 18 database. The migration does not create extensions or store candidate profiles, application submissions, or outreach data.

## Candidate profile endpoint

`PUT /profile` validates and saves the five documented profile fields; `GET /profile` returns them or a 404 before the first save. The profile is stored in PostgreSQL by Alembic revision `0002_candidate_profile`. The standard backend test command uses a memory store and needs no database. To run the PostgreSQL integration test, create a disposable database whose `POSTGRES_DB` ends in `_test`, set `RUN_PROFILE_DB_TESTS=1`, and run:

```sh
uv run --project backend --env-file .env python -m unittest backend.tests.test_profile
```

The test checks the database name before migration or data changes, runs Alembic upgrade, and deletes only the profile row before and after its checks. It never drops a database.

## Job-description analysis

The backend `JobAnalysisService` extracts requirements into the validated schema described in [`_docs/job-requirements-schema.md`](_docs/job-requirements-schema.md). Set `OPENAI_API_KEY` and `OPENAI_MODEL` in `backend/.env`; the example file leaves the key blank and the model unset. The service does not include candidate profile fields in its prompt. It limits input to 20,000 characters, each model request to 30 seconds and 2,048 output tokens, and the analysis to at most two total calls. See [`backend/docs/job-analysis.md`](backend/docs/job-analysis.md) for evidence validation and safe failure behavior. Tests use a fake model and do not require API credentials.

## Frontend API configuration

Copy `frontend/.env.example` to `frontend/.env.local` and set
`VITE_API_BASE_URL` to a local API address when one is available. Until then,
leave it unset: the page displays an API configuration message, and activating
the Find Jobs button sends no request. The current dashboard shell does not
perform searches even when the URL is configured.
