# Application database schema

The local API uses SQLAlchemy ORM models in `backend/app/db_models.py` and
creates missing tables on first data access. The connection comes from
`DATABASE_URL`; the default is SQLite at `backend/job_search_agent.db`. The
schema uses SQLAlchemy's portable JSON, string, boolean, and timestamp types.
There are no SQLite-specific SQL statements in the application store.

## Tables

| Table | Purpose | Stored data |
| --- | --- | --- |
| `app_candidate_profiles` | One candidate profile. | Profile fields serialized as JSON, keyed by the fixed `candidate` identifier. |
| `app_demo_listings` | Seeded fictional listings and their current review state. | Source/listing identifiers, sample listing JSON, and `unreviewed`, `saved`, `dismissed`, or `manual_review` status. |
| `app_search_runs` | Search query and retrievable response state. | UUID run ID, query JSON, terminal status, timestamps, complete synchronous response results, and persisted result summary. |

Search result data is stored as JSON so the API can preserve its response shape
without dialect-specific column types. The current examples are explicitly
synthetic and contain no source URLs or job requirements. Eligibility reasons
are included in a search response but omitted from the persisted summary, as
recorded for issue #18. Search-run and review data are retained in the selected
database; profile data is not seeded or fabricated.

## Configure a database

For local use, leave `DATABASE_URL` unset or set:

```text
sqlite:///./backend/job_search_agent.db
```

The SQLAlchemy engine and ORM definitions are prepared for additional dialects.
Add the database driver's dependency and verify schema creation and transaction
behavior before selecting a different database URL.
