# Course evidence and peer-review checklist

**Evidence checked:** 2026-11-17<br>
**Repository snapshot reviewed:** [`860aced`](https://github.com/CarlosKim94/job_search_agent/commit/860acedfec07dd0d90be7183aa4f3db6e1da6fc2) (the parent of this documentation-only evidence commit)

This index separates inspectable local product evidence from synthetic tests, blocked work, and reviews that have not been recorded. It is not a claim of public availability or live-source operation.

## Project and process references

- **Purpose/specification — documented:** [README](../README.md) describes the personal job-search assistant and human-review boundary; [AGENTS.md](../AGENTS.md) describes the project purpose and selected stack.
- **Active task tracker — documented:** [GitHub issues](https://github.com/CarlosKim94/job_search_agent/issues) are the active task tracker. Source access remains blocked under [#10](https://github.com/CarlosKim94/job_search_agent/issues/10). Hosting research [#23](https://github.com/CarlosKim94/job_search_agent/issues/23) is closed with no provider selected: the owner set a €0/month, €0 one-time ceiling and mandatory EU/EEA residency, and no researched option met both constraints. Deployment [#24](https://github.com/CarlosKim94/job_search_agent/issues/24) remains open/deferred pending later owner discussion and separate authorization.
- **Agent roles/process — documented:** [AGENTS.md](../AGENTS.md), [process instructions](process.md), [task template](task-template.md), [PM guidance](team/pm.md), [Software Engineer guidance](team/software-engineer.md), and [QA guidance](team/qa-engineer.md).

## Product evidence

| Area and status | What a reviewer can inspect / how to reproduce |
| --- | --- |
| **Frontend — verified local** | Inspect [`frontend/src/App.tsx`](../frontend/src/App.tsx), [`frontend/src/searchApi.ts`](../frontend/src/searchApi.ts), and their tests. Start with `npm run dev --prefix frontend`; set `VITE_API_BASE_URL` as in [`README`](../README.md#frontend-api-configuration) when using the standalone development server. |
| **Backend/API — verified local** | Inspect [`backend/app/main.py`](../backend/app/main.py), [`backend/app/health.py`](../backend/app/health.py), and API tests in [`backend/tests`](../backend/tests/). The local API is `http://localhost:8000`; readiness is `GET http://localhost:8000/health`. |
| **PostgreSQL/schema — documented** | Inspect [`_docs/database-schema.md`](database-schema.md) and [`backend/migrations/versions`](../backend/migrations/versions/). Compose uses PostgreSQL 18 and applies `alembic upgrade head` before API startup. Check the applied migration with `docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "select version_num from alembic_version"'`. PostgreSQL integration tests are disabled in the standard suite; no database contents are included as evidence. |
| **Automated tests — verified local** | From a clean checkout, install locked backend dependencies with `uv sync --project backend --locked`, then run `RUN_PROFILE_DB_TESTS=0 RUN_SEARCH_RUN_DB_TESTS=0 uv run --project backend --locked python -m unittest discover -s backend/tests`. Frontend: `npm ci --prefix frontend`, `npm test --prefix frontend`, and `npm run build --prefix frontend`. These are local command checks, not a claim that hosted CI passed. Synthetic and fake-provider tests do not represent live listings or source access. |
| **Local Compose startup — documented** | Follow [README: one-command local application](../README.md#one-command-local-application) and [`compose.yaml`](../compose.yaml). Set a local password in ignored `.env`, then run `docker compose up --build -d`; inspect `docker compose ps`, `curl --fail http://localhost:8000/health`, and the migration query above. Frontend: `http://localhost:5173`; API: `http://localhost:8000`. These loopback addresses are accessible only on the developer's machine; they are not reviewer-accessible public URLs. Default Compose has `db`, `api`, and `frontend`. |
| **GitHub Actions CI — documented; result not verified** | Inspect [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) for Python 3.13 backend tests, Node 24 frontend tests/build, and `docker compose config --quiet`. No passing run URL tied to the snapshot commit is recorded here, so no CI pass is claimed. |
| **Telemetry — documented, opt-in local-only** | See [observability documentation](../backend/docs/observability.md) and [#25](https://github.com/CarlosKim94/job_search_agent/issues/25). `APP_OBSERVABILITY_ENABLED=1` enables allowlisted JSONL on local backend stdout; it is disabled by default. No cloud telemetry, external alert delivery, or telemetry SaaS account is used. |
| **Local alert/viewer — verified with synthetic tests** | See [#26](https://github.com/CarlosKim94/job_search_agent/issues/26), [`backend/app/observability_viewer.py`](../backend/app/observability_viewer.py), and [`backend/tests/test_observability_viewer.py`](../backend/tests/test_observability_viewer.py). Reproduce against local logs with `docker compose logs --no-color --no-log-prefix --since 15m api | backend/.venv/bin/python -m backend.app.observability_viewer`; filter with `--trace-id UUID`. Viewer tests use synthetic JSONL only. No external alerts or transmission are used. |
| **Incident runbook — documented** | See [local incident runbook](../backend/docs/local-incident-runbook.md) and [#27](https://github.com/CarlosKim94/job_search_agent/issues/27). It gives local triage, fake-only reproduction, a redacted evidence boundary, and non-destructive rollback guidance. |
| **Source-backed search demo — BLOCKED / NOT PERFORMED** | [#10](https://github.com/CarlosKim94/job_search_agent/issues/10) has no permitted source/access decision. The fake discovery/model tests and synthetic viewer examples are tests, not live listings or real search results. Do not contact a source or use credentials until the owner confirms source, regional coverage, terms, and authorized access. |
| **Public deployment and final public demo URL — NOT PERFORMED / DEFERRED** | Hosting research [#23](https://github.com/CarlosKim94/job_search_agent/issues/23) is closed with no provider selected under the €0/month, €0 one-time, mandatory EU/EEA constraints. Public deployment remains deferred under open [#24](https://github.com/CarlosKim94/job_search_agent/issues/24), pending later owner discussion and separate explicit authorization. No public URL, provider account, paid resource, billing action, production secret, or deployment is recorded. |

## Peer-review checklist

These are review evidence fields, separate from product capabilities. No reviewers have been contacted and no review activity is inferred.

| Reviewer | Review target/link | Date | Status | Evidence/response link |
| --- | --- | --- | --- | --- |
| Not assigned | Not recorded | Not recorded | Not completed | Not recorded |
| Not assigned | Not recorded | Not recorded | Not completed | Not recorded |
| Not assigned | Not recorded | Not recorded | Not completed | Not recorded |

All command examples and records above use synthetic or redacted data. No candidate profile, credentials, personal contact details, raw listings, job descriptions, or telemetry payloads are included.
