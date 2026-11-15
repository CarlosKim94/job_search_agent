# Personal AI Job Search Agent — Architecture

## Goals

- Support the MVP workflow described in [`plan.md`](plan.md): discover jobs, analyse requirements, compare them with a candidate profile, persist results, and present them for user review.
- Provide clear full-stack evidence for the course, including a web frontend, API backend, database, tests, containerized local startup, CI/CD, deployment, and observability.
- Keep the local development footprint manageable because laptop disk space is limited.
- Keep deterministic decisions in application code and use an LLM for extraction and semantic assessment.

## Selected stack

| Area | Selected version | Role and rationale |
|---|---|---|
| Python runtime | **Python 3.13.x** (use the latest 3.13 patch; currently 3.13.18) | A mature supported line with broad dependency compatibility. Use `>=3.13,<3.14` consistently in local setup, containers, and CI rather than adopting the newest interpreter before all AI dependencies are verified. |
| API framework | **FastAPI 0.163.x** (current release 0.163.0) | Serves the frontend API and supports Python-based job-source integrations. Keep below FastAPI 1.0 for now and lock the resolved patch version. |
| LLM components | **LangChain 1.x** | Provides model integrations and structured extraction and assessment components. Use the v1 API and avoid mixing examples from the pre-1.0 API. |
| Workflow orchestration | **LangGraph 1.x** | Coordinates discovery, analysis, matching, routing, and persistence as a stateful workflow. Keep on the compatible v1 line with LangChain and lock the resolved patch version. |
| Frontend runtime | **Node.js 24.x LTS** | Runs the frontend development server, build, and tests. Node 24 is an LTS release and satisfies Vite's minimum Node requirement. |
| Frontend framework | **React 19.3.x** | Provides the dashboard UI and broad ecosystem support for the selected client-side architecture. |
| Frontend language | **TypeScript 5.9.x** | Supplies static checking for the React app. Use the stable 5.x line initially to reduce ecosystem churn while keeping compatibility with the React/Vite toolchain. |
| Frontend build tool | **Vite 8.3.x** | Builds and serves the client-side app. Vite 8 requires Node 20.19+ or 22.12+, which Node 24 LTS satisfies. |
| Relational database | **PostgreSQL 18.x** (currently 18.7) | Stores job listings, search runs, candidate profile data, assessments, and user review decisions. Use the current 18.x minor release and update patch releases regularly. |
| Local orchestration | **Docker Compose v2 or v5 CLI**, Compose Specification | Provides repeatable local startup. Use the `docker compose` command and omit the obsolete top-level Compose `version` field. |
| CI/CD | **GitHub Actions** | Runs automated checks and supports the planned development and production deployment workflow. Select supported action versions when the workflow is implemented and pin third-party actions to commit SHAs. |
| Telemetry | **OpenTelemetry Python SDK/API, same release line** | Instruments application traces, metrics, and logs for later course observability evidence. Keep API and SDK versions aligned and lock exporter/instrumentation packages with them. |
| Hosting | To be selected after the MVP | Choose a low-cost provider that supports the deployment, monitoring, and course demonstration needs. |

### Version selection and compatibility

Versions above are a **compatibility baseline checked on 2026-11-15**, not a permanent set of exact patch pins. Python 3.13 is intentionally selected instead of the newest Python line to give the LangChain/LangGraph and web stack time to establish broad wheel and dependency support. FastAPI's current release supports newer Python versions, while LangChain and LangGraph v1 require Python 3.10 or newer; Python 3.13 is within that intersection. [Python supported releases](https://www.python.org/downloads/), [FastAPI release notes](https://fastapi.tiangolo.com/release-notes/), [LangChain v1 release notes](https://www.langchain.com/blog/langchain-langgraph-1dot0), [OpenTelemetry Python version support](https://opentelemetry.io/docs/languages/python/).

The frontend runtime is Node 24 LTS. Vite's documented minimum is Node 20.19+ or 22.12+, so Node 24 satisfies the build-tool requirement; React 19.3 is the current React major line. [Node.js release schedule](https://nodejs.org/en/about/previous-releases), [Vite getting started](https://vite.dev/guide/), [React versions](https://react.dev/versions).

PostgreSQL 18 is the current supported major line, and 18.7 is the current patch release as of the review date. Use the PostgreSQL 18 image line locally and update to current 18.x security and bug-fix releases. Compose v2/v5 use the Compose Specification, so application services do not need to coordinate a Compose file version number. [PostgreSQL versioning policy](https://www.postgresql.org/support/versioning/), [Docker Compose history](https://docs.docker.com/compose/intro/history/).

To prevent dependency drift from causing incompatibilities, commit the Python lock file and npm lock file, use the same Python and Node major/minor lines in local development, Docker, and CI, and update dependencies as a reviewed group. The first implementation task that adds dependencies should resolve and run the complete backend and frontend checks; update this baseline if any selected package has a documented incompatibility. Do not use floating `latest` tags for production images. The OpenTelemetry Python project supports Python 3.10 and later; its Python logs signal is still marked in development, so treat trace and metric coverage as the stable core and verify log instrumentation before relying on it for grading. [OpenTelemetry Python status and version support](https://opentelemetry.io/docs/languages/python/).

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

