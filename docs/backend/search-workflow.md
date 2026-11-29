# Search workflow

`backend.app.search_workflow.build_search_workflow` builds a compiled LangGraph from injected discovery and persistence adapters plus the existing analysis, eligibility, and matching services. The graph itself does not call a source API, PostgreSQL, or a FastAPI route. Tests inject controlled adapters and service doubles.

The typed state carries the search query, validated profile, discovered and normalized listing records, per-listing results, persisted references, run status, safe failure reason, and bounded adapter-attempt counts. A discovered record includes the normalized `job_listings` fields plus transient `job_description` and optional `source_reference`. Those transient fields are stripped from the listing handed to persistence and never copied into failure messages.

For each listing, the graph extracts requirements and runs deterministic eligibility first. An explicit eligibility conflict yields an `excluded` result with its reasons and skips semantic matching and persistence. An uncertain eligibility result retains its reasons and continues through semantic assessment and the per-run persistence adapter. With the owner-approved #18 schema choice, that adapter returns no durable reference for uncertain results because #8 has no eligibility fields. Suitable listings are persisted normally.

Recoverable discovery and persistence adapter errors receive at most two attempts per adapter operation. Analysis, eligibility, matching, normalization, and non-recoverable adapter errors become a terminal `failed` run with a fixed safe failure code. Results and persisted references already collected remain in the terminal state. LangGraph has no automatic retry policy; model retry bounds remain those of the existing #13 service.

The run-level state is `pending`, `running`, `completed`, or `failed`. Per-listing status is `suitable`, `excluded`, or `uncertain`. The graph uses deterministic application nodes for normalization, eligibility, and routing and invokes only the existing job-analysis and candidate-matching services.
