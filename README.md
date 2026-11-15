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

## Frontend API configuration

Copy `frontend/.env.example` to `frontend/.env.local` and set
`VITE_API_BASE_URL` to a local API address when one is available. Until then,
leave it unset: the page displays an API configuration message, and activating
the Find Jobs button sends no request. The current dashboard shell does not
perform searches even when the URL is configured.
