# Listing normalization and in-memory deduplication

`backend.app.listing_normalizer.normalize_and_deduplicate_listings` accepts records using the `job_listings` field names and returns first-seen canonical records. It performs no database writes or source requests, and it does not mutate input records.

Identity is source-scoped and evaluated in this order:

1. The key pairs a non-empty `source_listing_id` (compared exactly and case-sensitively) with the normalized source. Source normalization trims/collapses whitespace and case-folds. A whitespace-only identifier is treated as absent; other ID strings, including surrounding whitespace, are preserved.
2. A usable HTTP or HTTPS `original_url`, compared after lowercasing scheme and host, removing the default port, fragment, and `utm_*`, `gclid`, and `fbclid` query parameters, sorting remaining query pairs, and removing trailing path slashes (while treating an empty path and `/` as the same root path). URL normalization is for comparison only; the first record's original URL is retained unchanged.
3. If there is no stable ID and no usable URL, an exact tuple of normalized title, company name, and location. Each field is trimmed, internal whitespace is collapsed, and case is folded; punctuation remains significant. If any field is blank or absent, the listing remains distinct. No fuzzy similarity is used.

The first record supplies the canonical source, ID, title, and original URL. Later duplicates fill a missing `company_name`, `location`, or `published_at`; a present value is never overwritten. The canonical `first_seen_at` is the earliest timestamp and `last_seen_at` the latest. ISO-8601 strings and `datetime` values are accepted for timestamp comparison; naive timestamps are treated as UTC, while the selected input values are preserved in their original representation.
