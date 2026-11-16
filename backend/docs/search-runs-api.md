# Manual search runs API

`POST /search-runs` accepts a JSON object with a non-empty `query` object. The request body is limited to 64 KiB, and the query must contain JSON values. The query schema is owned by the selected source adapter; the API passes it to the configured workflow unchanged.

The endpoint loads the saved candidate profile through the profile-store dependency and runs the configured workflow synchronously. A completed run returns HTTP 200 with a generated `run_id`, terminal `status`, and per-listing `results`. A failed run returns HTTP 502 with the same run identifier, terminal status, and a stable safe failure reason. A missing profile returns 404; unavailable workflow or profile storage returns 503. Invalid requests return 422 and oversized bodies return 413.

Every accepted request starts an independent manual run and receives a new identifier. Repeated requests are not deduplicated and the endpoint does not provide run retrieval or polling. The route does not make source or database calls directly; profile storage and workflow are injected dependencies. Listing descriptions and transient source references are omitted from the response. Requirement evidence text is returned as a quotation of at most 240 characters.
