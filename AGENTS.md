# Agent Instructions

## Project purpose

Build a personal job-search assistant that finds permitted job listings, extracts their requirements, compares them with a candidate profile, and presents evidence-based results for human review. Automatic applications and outreach are out of scope.

## Selected stack

- Backend: Python 3.13, FastAPI, LangChain, and LangGraph.
- Frontend: React 19, TypeScript, and Vite.
- Data: SQLite through SQLAlchemy, configured with `DATABASE_URL`.
- Local orchestration: Makefile; Docker Compose is optional and uses SQLite.
- Planned CI and telemetry: GitHub Actions and OpenTelemetry.

Keep persistence operations and column types database-agnostic through SQLAlchemy. SQLite is the current supported runtime; add and document a dialect and driver before relying on another database. See the [architecture notes](docs/outdated/architecture.md) for historical design context.

## Repository layout

- `backend/` — Python API, application code, and backend tests in `backend/tests/`.
- `frontend/` — React and TypeScript application; frontend tests live alongside source files in `frontend/src/`.
- `docs/` — supporting project documentation, process, schemas, and course evidence.
- `docs/backend/` — backend-specific behavior and runbooks.
- `docs/team/` — role-specific instructions for the [PM](docs/team/pm.md) and [Software Engineer](docs/team/software-engineer.md).
- `docs/outdated/` — archived planning, task, and architecture documents; use current GitHub issue descriptions for active task acceptance criteria.
- `openapi.yaml` — frontend/backend API agreement, kept aligned with FastAPI routes and frontend service calls.

## Task workflow

- Work on one GitHub issue at a time. The [issue tracker](https://github.com/CarlosKim94/job_search_agent/issues) is the active task tracker and build order; choose the next open issue in that order.
- The PM grooms the issue using the four sections in `docs/task-template.md` before implementation.
- Read the issue and relevant current documentation before changing files. Do not change the issue's acceptance criteria while implementing it.
- If an acceptance criterion is wrong, impossible, or conflicts with another, comment on the issue and wait for it to be clarified.
- Keep the issue open. Commit the work regularly and leave an issue comment describing the implementation and verification.
- Follow the detailed [process instructions](docs/process.md) and role guidance under `docs/team/`.

## Setup and verification

Run these commands from the repository root:

```bash
uv sync --project backend
uv run --project backend python -m unittest discover -s backend/tests
npm ci --prefix frontend
npm test --prefix frontend
npm run build --prefix frontend
```

## Coding and dependency conventions

- Keep configuration in environment variables. Document every new setting in `.env.example`; never hardcode deployment-specific values or check in secrets.
- Keep backend tests in `backend/tests/` and frontend tests beside their source files in `frontend/src/`.
- Add Python dependencies to `backend/pyproject.toml` and frontend dependencies to `frontend/package.json`. Ask the product owner before adding a dependency.
- Keep deterministic rules in application code. Preserve explicit, inferred, and unknown provenance for job requirements; do not turn missing information into an assumed fact.
- Preserve job-source attribution and original links, and follow the source's terms and rate limits. Do not scrape restricted sources.
- Keep the root `openapi.yaml` aligned with backend routes and frontend service calls; update it when either side of the API contract changes.
- Keep changes focused on the current issue and its named files and constraints.

## Privacy and product safety

- Treat CVs, candidate profiles, contact details, application history, credentials, and job-source data as sensitive.
- Do not put CV contents, contact details, credentials, or full job descriptions in logs, prompts, test fixtures checked into the repository, or telemetry unless the issue explicitly requires the data and a privacy-safe handling method is documented.
- Keep secrets out of source control and diagnostic output. Use synthetic data in tests.
- Do not fabricate listings, source URLs, job requirements, or candidate qualifications. Make uncertainty visible.
- Do not enable automatic applications, outreach, or other consequential external actions.

## Roles and handoffs

- **PM:** Grooms a task before implementation, makes acceptance criteria observable, considers edge cases, and links follow-up issues for moved scope. See [`docs/team/pm.md`](docs/team/pm.md).
- **Software Engineer:** Implements one groomed task without changing its acceptance criteria, stays within its constraints, writes tests, commits regularly, leaves the issue open, and comments with the implementation summary. If criteria are wrong, impossible, or contradictory, comment on the issue. See [`docs/team/software-engineer.md`](docs/team/software-engineer.md).
- **QA:** Independently checks every acceptance criterion and relevant edge case, runs the complete backend and frontend test suites and production build, and reports pass/fail evidence on the issue. QA reports gaps for correction and does not silently waive a failed criterion.

The handoff is PM to Software Engineer with a groomed issue; Software Engineer to QA with the commit and verification summary; QA to PM with independent results. The PM checks scope and criteria coverage, then presents the reviewable result to the product owner. The engineer leaves the issue open; the orchestrator closes it only after QA reports PASS, following [`docs/process.md`](docs/process.md).
