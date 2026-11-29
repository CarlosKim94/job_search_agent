# Personal AI Job Search Agent

Minimal backend and frontend scaffold. The application will help a job seeker
find listings and review explainable recommendations; it will not apply to jobs
or contact employers automatically.

## Repository layout

- `frontend/` — React/Vite application and frontend tests.
- `backend/` — FastAPI application, migrations, and backend tests.
- `docs/` — project documentation, including backend-specific notes under `docs/backend/`.
- `AGENTS.md` — coding-agent instructions.
- `openapi.yaml` — the frontend/backend API agreement.

## Continuous integration

GitHub Actions runs on pull requests targeting `main` and on pushes to `main`.
The workflow is [`.github/workflows/ci.yml`](.github/workflows/ci.yml); each
third-party action is pinned to an immutable commit SHA. Its visible checks are:

- Backend dependencies install with `uv sync --project backend --locked`, then
  `uv run --project backend --locked python -m unittest discover -s backend/tests`
  runs on Python 3.13.
- Frontend dependencies install with `npm ci --prefix frontend`, followed by
  `npm test --prefix frontend` and `npm run build --prefix frontend` as separate
  steps on Node.js 24.
- `docker compose config --quiet` validates Compose syntax and interpolation
  using a synthetic password value; CI does not build or start containers.

The standard backend job sets `RUN_PROFILE_DB_TESTS=0` and
`RUN_SEARCH_RUN_DB_TESTS=0`. PostgreSQL integration tests are intentionally
skipped; run them separately only against an explicitly configured disposable
database whose name ends in `_test`. CI does not configure PostgreSQL, OpenAI, or
job-source credentials and does not make paid-model or live-source calls.

To inspect a failed check, open the pull request's **Checks** tab (or the
repository's **Actions** tab), select the failed workflow run and job, then open
the red step to view its log.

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

[`openapi.yaml`](openapi.yaml) is the API agreement between the React frontend and FastAPI backend. It describes the profile, health, search-run, and review-decision endpoints. Update it when changing an API route or the frontend service layer. FastAPI's interactive local documentation is available at `http://localhost:8000/docs` while the backend is running.

From the repository root, create a local settings file once, then start the API:

```sh
cp backend/.env.example backend/.env
uv run --project backend --env-file backend/.env python -m backend.app.main
```

The API listens at `http://127.0.0.1:8000` by default. Set `POSTGRES_PASSWORD`
in the ignored backend `.env` to the local database password; set the host to
`127.0.0.1` when connecting to the Compose-published database from the host.
`GET /health` returns `{"status":"healthy"}` only when PostgreSQL is reachable
and the recorded Alembic revision matches the current migration head; otherwise it
returns HTTP 503 with `{"detail":"Service unavailable"}`. For standalone API
startup, apply migrations with the documented command before starting the server.

## One-command local application

Requirements: Docker Engine with Docker Compose, Node.js 24 and Python 3.13 only if
you also run the checks outside containers. The default Compose setup contains
three services: PostgreSQL 18, the FastAPI backend, and the Vite frontend.

From a clean checkout, create the ignored root settings file and set a local
PostgreSQL password:

```sh
cp .env.example .env
# Edit .env and set POSTGRES_PASSWORD to a local development password.
docker compose up --build -d
```

The database health check gates backend startup. The backend waits for PostgreSQL,
applies forward-only `alembic upgrade head`, then starts FastAPI. It reports
healthy only when PostgreSQL is reachable and its recorded Alembic revision
matches the current migration head. The frontend starts after the API is healthy.
Migration failures stop backend startup; inspect the service logs with
`docker compose logs api`. Startup never runs a downgrade or deletes data.

Open the frontend at <http://localhost:5173>, the API at
<http://localhost:8000>, and the database on `localhost:5432`. Change `FRONTEND_PORT`,
`API_PORT`, and `POSTGRES_PORT` in `.env` to resolve host-port conflicts. If you
change the frontend port, also update `FRONTEND_ORIGIN` to the matching browser
origin. The frontend calls `http://localhost:${API_PORT}` from the browser; inside
the Compose network the backend connects to PostgreSQL at `db:5432`.

Check startup and readiness:

```sh
docker compose ps
curl --fail http://localhost:8000/health
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "select version_num from alembic_version"'
```

The database is published only on loopback by default. `.env.example` contains
no password; Compose refuses to start until one is set in the ignored `.env`.

### Stop, restart, and retain local data

```sh
docker compose stop
docker compose start
```

Stopping and starting services preserves state. `docker compose down` removes the
containers and network but preserves the named `postgres_data` volume. The volume
is mounted at `/var/lib/postgresql`, the correct parent path for the versioned
data directory used by the PostgreSQL 18 image.

### Destructive local data cleanup

The following command permanently deletes all PostgreSQL data in the Compose
volume. Back up anything you need first. It is not part of normal startup or
shutdown:

```sh
docker compose down -v
```

Back up and restore the current database with:

```sh
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > db-backup.sql
cat db-backup.sql | docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"'
```

Keep database backups private; `db-backup.sql` is ignored by Git.

## Database schema migrations

The initial PostgreSQL schema is documented in [`docs/database-schema.md`](docs/database-schema.md) and managed with Alembic revisions under `backend/migrations/`. The migration command reads `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD` from the root `.env` file. Create that file from `.env.example` and set a local password before applying a migration.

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

The backend `JobAnalysisService` extracts requirements into the validated schema described in [`docs/job-requirements-schema.md`](docs/job-requirements-schema.md). Set `OPENAI_API_KEY` and `OPENAI_MODEL` in `backend/.env`; the example file leaves the key blank and the model unset. The service does not include candidate profile fields in its prompt. It limits input to 20,000 characters, each model request to 30 seconds and 2,048 output tokens, and the analysis to at most two total calls. See [`docs/backend/job-analysis.md`](docs/backend/job-analysis.md) for evidence validation and safe failure behavior. Tests use a fake model and do not require API credentials.

## Frontend API configuration

For standalone Vite development, copy `frontend/.env.example` to
`frontend/.env.local` and set `VITE_API_BASE_URL=http://localhost:8000`. Compose
sets the browser-facing URL from `API_PORT` automatically. Do not set a
container-only hostname such as `api` in this browser-facing variable.
