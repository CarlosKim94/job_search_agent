# Local application observability

Observability is disabled by default. To opt in for a local development process, set:

```sh
APP_OBSERVABILITY_ENABLED=1
```

For Docker Compose, add that setting to the API service's local environment only when you want these events. The application writes newline-delimited JSON to the backend process's local stdout. It does not configure an exporter, collector, telemetry account, remote endpoint, or third-party transmission. Container logs remain on the local Docker host unless the developer separately chooses to move them; this feature does not do so. Disable it by unsetting the variable or setting it to `0`.

## Events

The allowlisted event names are:

- `request.completed`: one per HTTP request, with a server-generated UUID `trace_id`, route template, method, HTTP status, duration in milliseconds, and safe outcome/category. Search requests include the generated `run_id` and terminal run status.
- `workflow.stage`: fixed-name LangGraph stages (`initialize`, `discover`, `normalize`, `process`, `persist`, `finalize`) with duration, outcome, generated run ID, and an allowlisted failure category when known.
- `readiness.checked`: readiness result with only `database_unavailable`, `migration_not_current`, or `readiness_unconfigured` when unhealthy.

Every event includes an ISO-8601 UTC timestamp, trace ID, templated route, method, status (null before an HTTP response exists), duration, outcome, terminal/current run status, safe failure category, run ID when generated, and stage when applicable. Uvicorn access logging is disabled so request paths, query strings, and framework request details cannot bypass this event schema.

The readiness event is emitted for the fixed `GET /health` route; it uses that route template and method even though it is emitted before the request-completion middleware runs.

Synthetic success example:

```json
{"timestamp":"2026-11-17T12:00:00Z","event":"workflow.stage","trace_id":"8f3a6e87-f816-4cee-9772-a75efdd25c21","route":"/search-runs","method":"POST","status":null,"duration_ms":4.2,"outcome":"succeeded","run_status":"running","failure_category":null,"run_id":"3146cc63-1253-4a43-8a62-fdf8ce28a4fd","stage":"discover"}
```

Synthetic failure example:

```json
{"timestamp":"2026-11-17T12:00:01Z","event":"request.completed","trace_id":"8f3a6e87-f816-4cee-9772-a75efdd25c21","route":"/search-runs","method":"POST","status":502,"duration_ms":28.1,"outcome":"failed","run_status":"failed","failure_category":"discovery_failed","run_id":"3146cc63-1253-4a43-8a62-fdf8ce28a4fd","stage":null}
```

## Inspecting a local run

1. Enable the setting only in the local backend environment and start the API in a local terminal or Compose stack.
2. Trigger a synthetic search. Find the `request.completed` event and note its UUID `trace_id` and `run_id`.
3. Filter local JSONL output by that exact trace ID. Compare the fixed workflow stages, duration, outcome, final status, and safe category. Success ends with `run_status: completed`; failure includes a fixed category such as `discovery_failed` or `persistence_failed`.
4. For `/health`, inspect `readiness.checked`; the body and event expose no database connection or driver detail.
5. Turn observability off after inspection by unsetting `APP_OBSERVABILITY_ENABLED` or setting it to `0`.

## Redaction and boundaries

Events are constructed from an explicit field allowlist. They never include request query strings/bodies, keywords, listing IDs/titles/companies/locations, profile fields, CV/contact information, descriptions, prompts/responses, evidence text, credentials, cookies, authorization headers, exception messages, or stack traces. Route names, stage names, HTTP methods, outcomes, and failure categories are bounded. Unexpected exceptions are converted to a generic response and `internal_error` event; logs do not contain raw exception detail.

Keep this stream local and treat it as operational metadata. Do not redirect it to cloud logging or install an exporter without a separate owner decision. This opt-in local feature does not authorize external telemetry or change the application's local-development boundary.
