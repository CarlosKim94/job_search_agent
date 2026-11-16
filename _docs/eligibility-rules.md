# Deterministic eligibility checks

`backend.app.eligibility.assess_eligibility(profile, requirements)` compares only explicit location, work-arrangement, and language criteria with the configured profile fields. The product owner designated `preferred_locations`, `work_arrangement`, and `languages`/proficiency as hard constraints when specified. The evaluator is pure and performs no LLM calls, network requests, or database writes.

An explicit location value is a string. It is compared with each preferred location after trimming, collapsing whitespace, and case-folding. Matching is exact; there is no geocoding, alias expansion, or fuzzy comparison. An empty preferred-location list is unrestricted. A mismatch with a non-empty list is a conflict.

An explicit work-arrangement value is one of `remote`, `hybrid`, `on_site`, or `any`. A profile value of `any` or a job value of `any` is unrestricted. Otherwise values must match exactly after trimming and case-folding.

An explicit language requirement uses a JSON object with `language` and `level`, for example `{"language": "English", "level": "C1"}`. Language names are compared after trimming, whitespace collapsing, and case-folding. Proficiency levels are ordered `A1 < A2 < B1 < B2 < C1 < C2 < native`; meeting or exceeding the stated job minimum is compatible. A missing profile language is uncertain, not a conflict. Conflicting duplicate profile levels are uncertain.

Only explicit supported criteria can conflict. Inferred criteria, unknown criteria, unsupported categories or values, and missing inputs produce per-criterion uncertainty. Other criteria, including semantic skill/experience fit, remain outside these deterministic rules. Aggregate outcome precedence is `excluded` when any criterion conflicts, otherwise `uncertain` when any criterion is uncertain, otherwise `suitable` when at least one criterion was evaluated and all are compatible. Empty requirements produce `uncertain` because there is nothing to verify.

Each criterion result carries the source criterion's category, value, provenance, and job evidence. Candidate evidence contains only the relevant profile values used by that rule. Every conflict or uncertainty includes a reason; overall `reasons` lists the reasons that determine the aggregate outcome.
