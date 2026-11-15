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

## Frontend API configuration

Copy `frontend/.env.example` to `frontend/.env.local` and set
`VITE_API_BASE_URL` to a local API address when one is available. Until then,
leave it unset: the page displays an API configuration message, and activating
the Find Jobs button sends no request. The current dashboard shell does not
perform searches even when the URL is configured.
