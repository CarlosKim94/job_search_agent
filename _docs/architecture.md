# Personal AI Job Search Agent — Architecture

## Goals

- Support the MVP workflow described in [`plan.md`](plan.md): discover jobs, analyse requirements, compare them with a candidate profile, persist results, and present them for user review.
- Provide clear full-stack evidence for the course, including a web frontend, API backend, database, tests, containerized local startup, CI/CD, deployment, and observability.
- Keep the local development footprint manageable because laptop disk space is limited.
- Keep deterministic decisions in application code and use an LLM for extraction and semantic assessment.

## Selected stack

| Area | Choice | Role and rationale |
|---|---|---|
| Backend language and API | Python + FastAPI | Serves the frontend API and supports the Python-based job-source integrations and AI workflow. |
| LLM components | LangChain | Provides model integrations and structured extraction and assessment components. |
| Workflow orchestration | LangGraph | Coordinates discovery, analysis, matching, routing, and persistence as a stateful workflow. |
| Frontend | React + TypeScript + Vite | Provides a separate, testable web dashboard and clear full-stack course evidence. Vite keeps the frontend build setup focused on a client-side app. |
| Relational database | PostgreSQL | Stores job listings, search runs, candidate profile data, assessments, and user review decisions. |
| Local orchestration | Docker Compose, kept minimal | Provides a repeatable local startup. Use only the services needed for the current milestone. |
| CI/CD | GitHub Actions | Runs automated checks and supports the planned development and production deployment workflow. |
| Telemetry | OpenTelemetry | Instruments application traces, metrics, and logs for later course observability evidence. |
| Hosting | To be selected after the MVP | Choose a low-cost provider that supports the deployment, monitoring, and course demonstration needs. |

## Alternatives considered

| Area | Selected option | Alternative | Tradeoff |
|---|---|---|---|
| Frontend | React + TypeScript + Vite | FastAPI server-rendered pages with Jinja2 and HTMX | Server-rendered pages would reduce frontend tooling and dependencies, but provide less evidence of a separately tested frontend and may be less convenient for a richer dashboard. |
| Frontend | React + TypeScript + Vite | A small client using vanilla JavaScript or Alpine.js | This would reduce framework setup, but can become harder to structure as filters, review actions, and workflow status views grow. |
| Frontend framework | Vite client-side app | Next.js | Next.js adds server-side rendering and routing features that the MVP does not currently need. Vite is the simpler fit for a dashboard backed by FastAPI. |
| Vector retrieval | Defer pgvector | PostgreSQL with pgvector | Adding vector search now would increase setup and dependency burden. First assess whether structured profile evidence and ordinary database queries are insufficient. |
| Observability deployment | OpenTelemetry instrumentation, dashboard services later | Run Grafana, Prometheus, Loki, and Tempo locally from the start | The complete local stack can provide a strong demonstration, but uses additional disk and operational effort. Add it when the application workflow is stable and course evidence requires it. |

## MVP architecture

```text
React + TypeScript + Vite dashboard
                  |
                  v
             FastAPI API
                  |
                  v
      LangGraph search workflow
       |          |          |
   discovery   analysis   matching
       |          |          |
       +------ PostgreSQL ---+
                  |
                  v
        Results and review UI
```

The workflow uses job-source APIs or other permitted sources. LangChain handles structured LLM tasks within the workflow. Application code handles deduplication, explicit eligibility rules, validation, and retry limits. PostgreSQL is the persistent store. The dashboard links to original listings and presents match evidence and uncertainty for user review.

## Disk-conscious development

- Keep PostgreSQL as the only required stateful local service for the MVP. Do not add Redis, a separate queue, or a standalone vector database without a demonstrated need.
- Defer pgvector until profile retrieval needs justify it.
- Keep Docker Compose limited to the application and database services needed for the current milestone. Avoid running the full observability stack locally until it is needed for the course demonstration.
- Keep Python and JavaScript dependencies focused on packages used by the application.
- Docker images and volumes, frontend dependencies, and database data are the main local storage areas to monitor. Database volumes contain persistent data; back them up before removing them to reclaim space.
- Use GitHub Actions and hosted services for CI and deployment rather than installing those systems on the laptop.

## Later decisions

- Select the first permitted job source and verify its access terms and limits.
- Choose hosting based on cost, deployment needs, and course demonstration requirements.
- Decide whether the dashboard needs richer client-side state management after the initial flows exist.
- Add pgvector only if retrieval materially improves evidence matching.
- Add local telemetry dashboards only when the MVP is stable enough to instrument and demonstrate them.

