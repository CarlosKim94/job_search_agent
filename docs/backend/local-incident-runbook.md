# Local incident response runbook

The responder is the project owner/developer handling a local report or terminal alert. This is a solo, local-development workflow; it assumes no staffed on-call schedule, hosted uptime monitor, or external notification channel. Telemetry and alerts stay on the local machine.

## Start with the local symptom

When a search fails, note the approximate local time and check the API's readiness endpoint:

```sh
curl --fail --silent --show-error http://localhost:8000/health
```

The endpoint returns only a safe readiness result. A healthy response does not prove a search source is available. If telemetry is disabled or unavailable, keep the investigation limited to the symptom and safe health result; enable telemetry only for a controlled local reproduction.

## Enable telemetry and inspect a trace

Opt-in telemetry (#25) is disabled by default. For a local Compose stack, set `APP_OBSERVABILITY_ENABLED=1` in the root `.env` and recreate only the API service:

```sh
docker compose up -d --force-recreate api
```

Remove the setting or set it to `0` and recreate the API to disable telemetry. Start the #26 viewer in another terminal against recent API logs:

```sh
docker compose logs --no-color --no-log-prefix --since 15m api | backend/.venv/bin/python -m backend.app.observability_viewer
```

For a continuing stream, use `docker compose logs --follow --no-color --no-log-prefix --since 15m api` and pipe it to the same viewer. Ctrl+C finalizes summaries for the events already read. The viewer prints a local alert for a failed `POST /search-runs` completion (5xx or failed run); copy its `trace_id` and `run_id` if present. Inspect only that trace:

```sh
docker compose logs --no-color --no-log-prefix --since 15m api | backend/.venv/bin/python -m backend.app.observability_viewer --trace-id 8f3a6e87-f816-4cee-9772-a75efdd25c21
```

Replace the example UUID with the alert's trace ID. Read the safe `request.completed` and `workflow.stage` rows and their final summary. The viewer accepts only the #25 event schema; it suppresses unknown fields and never echoes malformed input. A failure category narrows the next check but does not establish a root cause.

## Triage by safe category

| Allowlisted category | One safe next action |
| --- | --- |
| `database_unavailable`, `migration_not_current`, `readiness_unconfigured` | Inspect local `GET /health`; do not include connection strings or raw database output in notes. |
| `discovery_failed` | Record the category and trace ID, then stop and request the source decision described below. |
| `normalization_failed`, `analysis_failed`, `eligibility_failed`, `matching_failed` | Rerun the corresponding focused local test with its fake dependency; do not use a real posting or paid model. |
| `persistence_failed` | Rerun the relevant persistence/workflow test with its in-memory or fake persistence adapter; do not modify or reset the local database as triage. |
| `client_error`, `invalid_request`, `not_found` | Check only the safe route template and status against the API contract; do not copy the submitted body or query. |
| `profile_unavailable`, `workflow_unavailable`, `workflow_failed`, `workflow_nonterminal`, `internal_error` | Preserve the redacted evidence below and inspect the relevant code/test locally; stop if resolving it requires source access, secrets, external services, or a data change. |

Categories are classifications emitted by the application, not root-cause diagnoses. If the category is missing or the safe evidence is insufficient, ask the owner for direction rather than expanding collection.

### `discovery_failed`: stop at blocked #10

Issue [#10](https://github.com/CarlosKim94/job_search_agent/issues/10) is blocked pending a permitted source decision. Do not contact a real source, try credentials, select an unapproved source, or propose source-specific code until the source, regional coverage, terms, and authorized access are confirmed. The safe next action is to record `discovery_failed` and its trace ID and request that required source decision. A fake test can verify failure handling; it cannot establish source availability or authorize access.

## Controlled reproduction

The existing failure regression uses a fake discovery adapter and fake persistence; it makes no source, model, or database call. Run it with database integration flags off:

```sh
RUN_PROFILE_DB_TESTS=0 RUN_SEARCH_RUN_DB_TESTS=0 backend/.venv/bin/python -m unittest backend.tests.test_search_workflow.SearchWorkflowTest.test_discovery_retry_exhaustion_is_terminal_and_safe
```

Expected result: one test passes, the fake discovery adapter exhausts its bounded retries, and the workflow reports the safe `discovery_failed` category. The test does not print listing data or raw exception details.

### Synthetic viewer exercise

The following uses a synthetic allowlisted event with fixed non-sensitive UUIDs. It does not call the API, source, model, or database. Copy the JSON line to a temporary terminal pipe or paste it to the viewer's stdin:

```sh
printf '%s\n' '{"timestamp":"2026-11-17T12:00:01Z","event":"request.completed","trace_id":"8f3a6e87-f816-4cee-9772-a75efdd25c21","route":"/search-runs","method":"POST","status":502,"duration_ms":28.1,"outcome":"failed","run_status":"failed","failure_category":"discovery_failed","run_id":"3146cc63-1253-4a43-8a62-fdf8ce28a4fd","stage":null}' | backend/.venv/bin/python -m backend.app.observability_viewer
```

Expected safe output includes an `EVENT` row, one `ALERT failed search` with those trace/run IDs and `failure_category=discovery_failed`, a `NEXT` line that directs inspection of the workflow events/category before any manual retry, and a `SUMMARY` row. The trace-filter form is:

```sh
printf '%s\n' '{"timestamp":"2026-11-17T12:00:00Z","event":"workflow.stage","trace_id":"8f3a6e87-f816-4cee-9772-a75efdd25c21","route":"/search-runs","method":"POST","status":null,"duration_ms":4.2,"outcome":"failed","run_status":"failed","failure_category":"discovery_failed","run_id":"3146cc63-1253-4a43-8a62-fdf8ce28a4fd","stage":"discover"}' | backend/.venv/bin/python -m backend.app.observability_viewer --trace-id 8f3a6e87-f816-4cee-9772-a75efdd25c21
```

Expected filtered output contains `stage=discover`, the safe `discovery_failed` category, and a summary for the specified trace; it does not contain an alert because this line is a stage event, not a request completion. A local run may use the fake test above and this synthetic event to verify handling, then record the result and stop for the #10 source decision. The exercise changes no production code or data.

## Redacted evidence and fix proposal

Keep any evidence bundle local and include only:

- Event timestamp, `trace_id`, and `run_id` when present.
- Route template, HTTP status, duration, workflow stage, and safe failure category.
- Relevant source-code file/line references.
- Exact local test command and its pass/fail result.

Do not collect request queries or bodies, profile/CV data, source listing IDs/details, titles, companies, locations, job descriptions, prompts, evidence quotations, credentials, raw exceptions, stack traces, or unfiltered logs. Keep only the minimum redacted event rows needed to explain the failure.

A proposed code fix must be one focused change, include a regression test using a fake dependency, and name the relevant local verification command. Passing locally shows only that the proposal works with the local fake; it does not show live-source availability or production health. The project owner reviews the evidence and approves the proposal before merge. The owner separately approves any source/access decision before source-specific changes and explicitly authorizes any external action. The coding agent does not contact others, create accounts, transmit telemetry, or deploy.

## Rollback

For an uncommitted proposal, inspect `git status --short` and `git diff` and discard only the specifically reviewed files with the normal editor or version-control workflow. For a reviewed commit, inspect its diff and use a revert commit after human review. Do not use destructive database, volume, or migration-downgrade commands as incident triage. Turning off telemetry only requires removing `APP_OBSERVABILITY_ENABLED` or setting it to `0`, then recreating the API service; it does not require clearing the database or Docker volume.
