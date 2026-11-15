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

## Frontend API configuration

Copy `frontend/.env.example` to `frontend/.env.local` and set
`VITE_API_BASE_URL` to a local API address when one is available. Until then,
leave it unset: the page displays an API configuration message, and activating
the Find Jobs button sends no request. The current dashboard shell does not
perform searches even when the URL is configured.
