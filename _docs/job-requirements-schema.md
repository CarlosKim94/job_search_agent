# Structured job-requirements schema

`backend.app.job_requirements.JobRequirements` is the typed, JSON-serializable model for extracted listing requirements. It contains zero or more criteria and does not perform extraction, matching, or persistence.

Each criterion has one category (`role`, `location`, `seniority`, `skill`, `experience`, `language`, `work_arrangement`, or `other`), a JSON-compatible value, one provenance state, and an evidence list. Repeated criteria such as skills or languages are separate entries. Evidence can hold supporting posting text, a source reference, or both; empty evidence items are invalid.

For `explicit` and `inferred` criteria, the value must be non-null and at least one evidence item is required. For `unknown`, the value must be null; evidence is optional and may preserve the posting context that was ambiguous or absent. The schema never supplies a guessed value or a default qualification.

Synthetic examples and malformed-input tests live in `backend/tests/fixtures/job_requirements_examples.json` and `backend/tests/test_job_requirements.py`. Example round-trip:

```python
requirements = JobRequirements.model_validate_json(example_json)
serialized = requirements.model_dump_json()
restored = JobRequirements.model_validate_json(serialized)
```
