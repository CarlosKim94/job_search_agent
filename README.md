# Personal AI Job Search Agent

Local-first job search assistant with a React frontend and FastAPI backend. The
current search source is clearly labeled synthetic demo data; live job sources
and candidate matching are not configured. The app does not apply to jobs or
contact employers.

## Quick start

Requirements: Python 3.13, `uv`, Node.js 24, and npm. From the repository root:

```sh
make install
make dev
```

Open <http://localhost:5173> for the frontend. The API runs at
<http://localhost:8000>, with interactive docs at <http://localhost:8000/docs>.
Press Ctrl-C in the terminal to stop both servers.

The API defaults to a SQLite file at `backend/job_search_agent.db`. Profile,
search-run, and review data persist across backend restarts. Demo listings are
seeded on first startup and are marked as synthetic examples in the UI.

## Database configuration

The current backend is configured for SQLite. Database access uses SQLAlchemy
and portable table definitions to make adding other dialects easier. When
`DATABASE_URL` is unset, the backend uses:

```text
sqlite:///./backend/job_search_agent.db
```

To change it for one local run:

```sh
DATABASE_URL=sqlite:///./backend/alternate.db make backend
```

Or copy `backend/.env.example` to `backend/.env`, edit `DATABASE_URL`, and run
`make backend`. The backend target loads that ignored local settings file when
it exists. SQLAlchemy table definitions use portable JSON, string, boolean, and
timestamp columns; configure a SQLAlchemy-compatible driver and connection URL
to use another database later. A connection URL alone does not add a database
dialect; the matching driver and any database-specific setup must also be added.

The database schema and demo listings are initialized on the first profile or
search request. The API does not require Docker or a separate database service.

## Docker Compose (optional)

Compose runs the API and frontend locally. Its default SQLite database is kept
in a named Docker volume:

```sh
cp .env.example .env
docker compose up --build
```

The default API and frontend ports are 8000 and 5173. Compose binds both to
loopback. Stopping the containers preserves the `app_data` volume; `docker
compose down -v` deletes that local database.

## Development checks

```sh
make test
make build
```

Or run backend and frontend commands separately:

```sh
make backend
make frontend
```

`openapi.yaml` is the API agreement for the frontend and backend. Project
instructions are in `AGENTS.md`; supporting documentation is under `docs/`.
