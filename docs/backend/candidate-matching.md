# Semantic candidate fit

`backend.app.candidate_matching.CandidateMatchService` assesses skill and experience criteria only. It receives validated `Profile` and `JobRequirements` models, but the prompt contains only `Profile.skills`, `Profile.experience_years`, and job criteria whose category is `skill` or `experience`, including their provenance and #12 evidence. Location, work arrangement, language, and other profile fields are excluded. Deterministic eligibility decisions remain in `backend.app.eligibility`.

Each result preserves the job criterion index and provenance. Candidate evidence contains only exact profile values; job evidence must match evidence attached to that criterion. Supporting, missing, and conflicting evidence are kept separately. A gap means the profile does not provide supporting evidence; it does not assert that the candidate lacks the qualification. An unknown result means the requirement or comparison is insufficiently known.

The model score is a normalized semantic-fit estimate from 0 to 1, not a calibrated probability. The outcome is derived from criterion statuses and the score: `unknown` with a null score when there are no assessable criteria; `match` when all assessable criteria are supported, there is no uncertainty, and score is at least 0.75; `no_match` when no criterion is supported and score is below 0.40; otherwise `partial_match`. Uncertainty is true when any criterion is unknown, has a gap, or has inferred provenance. `no_match` is a semantic assessment only and is not a hard eligibility exclusion.

Tests inject a controlled LangChain model with synthetic profiles and requirements. They do not call the configured OpenAI provider or write assessment rows.
