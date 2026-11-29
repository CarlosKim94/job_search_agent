# Initial database schema

The versioned schema is managed with Alembic in `backend/migrations/`. The initial revision is `0001_initial_schema`; revision `0003_search_run_identifier` adds the public UUID run identifier, and `0004_run_analysis_snapshot` pins each run/listing association to the analysis used in that run. Identifiers use PostgreSQL identity columns; timestamps use `timestamptz` and default to the database clock where applicable. No database extension is required.

## Tables

| Table | Purpose | Key fields and requiredness | Relationships and delete behavior |
| --- | --- | --- | --- |
| `job_listings` | Canonical job listing and source attribution. | `id` primary key; `source`, `source_listing_id`, `original_url`, and `title` required; `company_name`, `location`, and `published_at` optional; `first_seen_at`, `last_seen_at`, `created_at`, `updated_at` required with `now()` defaults. | Unique on (`source`, `source_listing_id`) so one source listing is not duplicated. Parent of search associations, analyses, and the current review decision. Deleting a listing cascades to those child records. |
| `search_runs` | One query/search execution and its lifecycle timestamps. | `id` primary key; unique `run_identifier` UUID; `query` JSONB and `status` required; `started_at` required with `now()` default; `completed_at` optional. Status is limited to `pending`, `running`, `completed`, or `failed`. | Parent of `search_run_listings`; deleting a search run cascades to its associations. |
| `search_run_listings` | Join table recording listings returned by each search and the analysis snapshot used in that run. | (`search_run_id`, `job_listing_id`) composite primary key; nullable `analysis_id` pins the analysis version; `found_at` required with `now()` default. | Foreign keys to `search_runs` and `job_listings`; deletion of either parent cascades to the association row; deleting an analysis sets `analysis_id` to null. |
| `job_analyses` | A versioned requirement analysis for a listing. | `id` primary key; `job_listing_id` and positive `analysis_version` required; `summary` optional; `analyzed_at` required with `now()` default. | Foreign key to `job_listings` with `ON DELETE CASCADE`; unique on (`job_listing_id`, `analysis_version`). Parent of requirements and match assessments; deleting an analysis cascades to both. |
| `job_requirements` | Structured requirements extracted for one analysis. | `id` primary key; `analysis_id`, `requirement_text`, and `provenance` required; `category` optional; `created_at` required with `now()` default. Provenance is constrained to `explicit`, `inferred`, or `unknown`. The repository stores each criterion's JSON-serialized value in `requirement_text`. | Foreign key to `job_analyses` with `ON DELETE CASCADE`. |
| `match_assessments` | Fit outcome attached to an analysis. | `id` primary key; `analysis_id`, `match_outcome`, and `assessed_at` required; `score` optional and constrained to 0–1. Outcome is constrained to `match`, `partial_match`, `no_match`, or `unknown`. | Foreign key to `job_analyses` with `ON DELETE CASCADE`. |
| `review_decisions` | Current human review status for a listing. | `id` primary key; `job_listing_id`, non-empty `review_status`, and `decided_at` required; `decided_at` defaults to `now()`. | Foreign key to `job_listings` with `ON DELETE CASCADE`; unique on `job_listing_id`, so at most one current decision is stored per listing. |
| `candidate_profile` | The single saved candidate profile used by later matching features. | `id` primary key fixed to `1` by a check constraint; `skills`, `languages`, and `preferred_locations` are JSONB arrays; `experience_years` is non-negative; `work_arrangement` is constrained to `remote`, `hybrid`, `on_site`, or `any`. | The fixed key plus primary key enforce one profile row at the database level. Updated through an atomic PostgreSQL upsert. |

## Scope boundaries

The schema does not store application submission/status, employer outreach fields, a complete CV, contact details, full source job descriptions, eligibility outcomes/reasons, or structured criterion evidence. By owner decision on issue #18, those eligibility explanations and evidence remain in the synchronous API result only. Because the schema has no eligibility field, eligibility-excluded and eligibility-uncertain listings are omitted from durable search-run results and are never encoded as semantic match outcomes. Requirement provenance remains explicit in `job_requirements.provenance`; no missing value is converted to an assumed fact.

## Applying revisions

From the repository root, set a local password in the ignored `.env` copied from `.env.example`, then run:

```sh
uv run --project backend --env-file .env alembic -c backend/alembic.ini upgrade head
```

Run the same command again to verify that no pending revision remains. Use an empty disposable PostgreSQL 18 database when checking the initial migration.
