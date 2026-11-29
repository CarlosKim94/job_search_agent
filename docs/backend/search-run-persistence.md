# Search-run persistence

Search runs and review decisions are stored by `SQLAlchemyStore` in
`backend/app/store.py`. The store uses the shared engine configured by
`DATABASE_URL` and portable ORM models in `backend/app/db_models.py`.

`POST /search-runs` matches the requested keywords and region against the
seeded synthetic examples. It stores the query, full response results, and a
persisted summary. `GET /search-runs/{run_id}` reloads that summary and reflects
the latest review state. `PUT /review-decisions` updates the current decision
for a seeded listing. Profile state is stored separately in the candidate
profile row.

Eligibility explanations are returned only in the immediate search response;
the stored summary sets `eligibility_explanations_available` to `false` per the
owner decision for issue #18. Current seeded listings contain no real posting
URL, job description, or requirements and are never presented as assessed real
vacancies.

SQLite is the supported runtime. The store uses SQLAlchemy sessions and
database-neutral JSON, string, boolean, and datetime columns. To add another
dialect, configure its driver and connection URL and verify it against the
portable models before using it.
