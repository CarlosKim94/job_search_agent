# Agent Instructions

## Commands

- `uv sync --project backend` — install backend dependencies
- `uv run --project backend python -m unittest discover -s backend/tests` — run backend tests
- `npm ci --prefix frontend` — install frontend dependencies from the lockfile
- `npm test --prefix frontend` — run frontend tests
- `npm run build --prefix frontend` — build the frontend

## Rules

- `_docs/tasks.md` is the build order and `_docs/architecture.md` is the design. Read the task and the part of the architecture it touches before building it
- Configuration comes from the environment. A new setting means a new env var and a line in `.env.example`, never a hardcoded value or a checked-in secret.
- Backend tests live in `backend/tests/`; frontend tests live alongside their source files in `frontend/src/`.
- Add Python dependencies in `backend/pyproject.toml` and frontend dependencies in `frontend/package.json`. Ask before adding a dependency.
- Commit regularly.
