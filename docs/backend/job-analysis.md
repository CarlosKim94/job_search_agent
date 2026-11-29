# Job-description analysis

`backend.app.job_analysis.JobAnalysisService` turns one supplied posting into the validated `JobRequirements` schema. It accepts only the job description and an optional source reference; no candidate profile is passed to the prompt. The posting is serialized as JSON data inside an untrusted user message. The system message instructs the model to ignore instructions in the posting and extract only evidence-supported facts.

Explicit and inferred criteria must contain exact supporting excerpts from the posting or echo the caller-provided source reference. The caller reference is included unchanged in the prompt; the #12 Pydantic evidence model strips surrounding whitespace, so grounding checks compare against that schema-normalized reference. The service rejects ungrounded evidence, retries at most once, and then raises `JobAnalysisError` with a safe reason. Missing or ambiguous facts remain unknown with null values.

The configured model uses `OPENAI_API_KEY` and `OPENAI_MODEL`. Each request is limited to 30 seconds and 2,048 output tokens; provider retries are disabled so the service controls the maximum of two total model calls. Descriptions over 20,000 characters are rejected before model invocation. Error messages do not include the posting, provider response, or credential.

Tests inject a controlled LangChain chat model and make no provider calls. They cover schema validation, evidence grounding, bounded retries and failures, input size, and prompt privacy.
