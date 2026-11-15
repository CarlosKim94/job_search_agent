# Personal AI Job Search Agent — Project Plan

**Status:** Planning / specification draft  
**Development approach:** AI-native development using the Codex desktop app  
**Course:** AI Dev Tools Zoomcamp final project

## 1. Project vision

Build a **Personal AI Job Search Agent** that is genuinely useful for finding and assessing job opportunities, rather than only a portfolio demonstration. The system will discover jobs, analyse their requirements, compare them against a candidate profile, and present evidence-based recommendations. It will eventually support application tracking, company research, and drafting application materials, while leaving application submission under the user's control.

## 2. Problem and target user

Job searching involves repeatedly browsing postings, reading long descriptions, checking eligibility (especially language and location requirements), evaluating fit, and tracking applications. This is time-consuming and easy to repeat unnecessarily.

**Initial target user:** An individual job seeker seeking AI, ML, data, analytics and automation roles, particularly in the Netherlands and Germany. The app should remain configurable for other candidates and markets.

**Success means:** Less time spent reviewing irrelevant jobs; clear explanations of why opportunities are or are not suitable; reliable links to original postings; and an organised record of reviewed jobs.

## 3. Product scope

### MVP — Job discovery and matching

1. User starts a search with a **Find Jobs** button (manual trigger first).
2. Collect job listings from legitimate, accessible APIs or other permitted sources.
3. Deduplicate listings and preserve original source links and timestamps when available.
4. Use an LLM to extract structured requirements: role, location, seniority, skills, experience, language, work arrangement, and other explicitly stated eligibility criteria.
5. Compare requirements with a user-supplied CV/profile and preferences, using evidence from the profile.
6. Distinguish **explicit requirements**, **inferences**, and **unknowns**; never silently assume missing information.
7. Apply deterministic rules for clear constraints and use an LLM for semantic fit assessment.
8. Rank jobs with an explainable match assessment, including supporting and missing evidence.
9. Route uncertain cases to manual review; support bounded retries for recoverable errors.
10. Save jobs, assessments, and review status in PostgreSQL.
11. Display results in a usable web dashboard with links to original listings.

### Later enhancements

- Scheduled daily searches and notifications, after the manual workflow is reliable.
- Company research and role-specific preparation.
- Application tracking (saved, applied, interview, rejected, etc.).
- Tailored CV suggestions and cover-letter drafts, always reviewed by the user.
- Additional sources, filters, and configurable user profiles.
- Human review and checkpoint/resume of longer workflows.

**Out of scope initially:** Automatic job application submission; mass outreach; bypassing job-board restrictions; guaranteeing eligibility or interview outcomes; complex multi-agent behaviour without a concrete need.

## 4. Main user journey

1. User provides a CV/profile and sets search preferences.
2. User clicks **Find Jobs**.
3. The backend starts a LangGraph workflow.
4. A discovery node queries supported job sources through Python/API tools.
5. An analysis node uses LangChain and an LLM to produce structured job requirements.
6. A matching node uses profile evidence (and retrieval where useful) to assess fit.
7. LangGraph routes each job based on clear constraints, assessment quality, and uncertainty.
8. Valid results are deduplicated, ranked, persisted, and shown in the dashboard.
9. User reviews, saves, dismisses, or flags a result for follow-up.

### Illustrative routing example

A posting explicitly requires fluent German. The structured analysis captures that requirement. A deterministic eligibility rule compares it against the user's stated language capability, then routes the job to a filtered or manual-review category according to the user's preferences. An ambiguous language requirement must remain **unknown** rather than being invented.

## 5. Why LangChain and LangGraph

### LangChain — LLM application components

- Model integrations and prompt templates.
- Structured extraction of job requirements.
- CV/profile document loading, chunking, and retrieval where appropriate.
- Evidence-based candidate/job comparison.
- Optional tools and output validation.

### LangGraph — Stateful workflow orchestration

- Nodes for discovery, analysis, matching, and persistence.
- Shared workflow state and conditional edges.
- Routing based on eligibility, missing evidence, or errors.
- Bounded retries and failure handling.
- Checkpointing and human-in-the-loop review when added.

**Design principle:** Do not use an LLM for deterministic tasks such as deduplication, numeric comparisons, or enforcing retry limits. Do not introduce multiple application agents merely for appearance. A simple LangGraph with one LLM and well-defined tools is sufficient to begin.

### Initial workflow

```text
Frontend: Find Jobs
        |
        v
FastAPI backend
        |
        v
LangGraph: discover_jobs (job APIs / Python tools)
        |
        v
analyse_job (LangChain + LLM structured output)
        |
        v
match_candidate (profile evidence + LangChain + LLM)
        |
        v
conditional routing (suitable / uncertain / excluded / error)
        |
        v
save_results (PostgreSQL)
        |
        v
Results dashboard
```

The initial four conceptual nodes are `discover_jobs`, `analyse_job`, `match_candidate`, and `save_results`; routing, validation, and error handling may be explicit nodes or edges as implementation requires.

## 6. Proposed technology stack

| Area | Choice | Status |
|---|---|---|
| Development coding agent | Codex desktop app | Selected |
| Language | Python | Selected |
| LLM API | OpenAI API | Planned; separately billed |
| LLM components | LangChain | Selected |
| Workflow orchestration | LangGraph | Selected |
| Backend | FastAPI | Planned |
| Frontend | Web dashboard; framework TBD | Open |
| Relational database | PostgreSQL | Planned |
| Vector search | pgvector if retrieval needs it | Tentative |
| Tests | pytest, integration tests, frontend tests | Planned |
| Containerization | Docker + Docker Compose | Planned |
| CI/CD | GitHub Actions | Planned |
| Telemetry | OpenTelemetry | Planned |
| Dashboards / metrics / logs / traces | Tooling TBD; course examples include Grafana, Prometheus, Loki, Tempo | Open |
| Hosting | TBD | Open |

Use a minimal, maintainable implementation and avoid unnecessary infrastructure before the basic app works.

## 7. Acceptance criteria — MVP draft

- **AC1:** A user can enter or upload a candidate profile and configure basic search preferences.
- **AC2:** Clicking **Find Jobs** starts a search and returns jobs from at least one supported source.
- **AC3:** Each result links to the original job posting; duplicate results are consolidated.
- **AC4:** The system extracts key requirements into a validated structured schema.
- **AC5:** The system distinguishes explicitly stated requirements from unknown or inferred ones.
- **AC6:** The system assesses a job against the user's profile and explains the match using concrete evidence.
- **AC7:** Clear eligibility constraints are applied consistently; ambiguous cases are flagged rather than silently rejected.
- **AC8:** A user can view, save, dismiss, and review results in the dashboard.
- **AC9:** Jobs and assessments persist across application restarts.
- **AC10:** Recoverable failures have bounded retries; other failures are visible and do not hang the workflow.
- **AC11:** Unit and integration tests cover the critical search, extraction, routing, and persistence paths.
- **AC12:** The local application can be started with a documented single command.

These are draft criteria; refine them into testable GitHub Issues before implementation.

## 8. AI-native development workflow

Following the course's five-part methodology:

1. **Specify:** Write and review `plan.md`, define acceptance criteria, select scope.
2. **Plan:** Decide architecture, write modular technical docs, create a public task tracker (GitHub Issues).
3. **Engineer context:** Create `AGENTS.md` for project rules, commands, conventions, and relevant documentation.
4. **Define development-agent roles:** Product Manager (requirements), Software Engineer (implementation/tests), QA (independent verification). Define handoffs and a clear pass/fail loop.
5. **Implement incrementally:** Codex works on one small, verifiable issue at a time; inspect changes and run tests.
6. **Full stack:** Build frontend, backend, and database with local one-command startup.
7. **Quality and deployment:** Unit, integration, and frontend tests; Docker Compose; public deployment.
8. **CI/CD:** Automated tests, development deployment, manually approved production deployment, and a rollback path.
9. **Observe:** Collect correlated logs, metrics, and traces without leaking CVs, credentials, or other private data.
10. **Alert and respond:** Configure a user-impacting alert and an on-call coding agent that investigates and proposes or safely implements a verified fix.
11. **Document evidence:** Record screenshots, test results, deployment links, and implementation evidence for grading.

### Division of responsibilities

- **User:** Product owner; chooses priorities, validates usefulness, approves consequential actions.
- **ChatGPT:** Planning, architecture explanation, specification refinement, code-review guidance.
- **Codex desktop app:** Primary coding agent, local implementation, testing and debugging.
- **Development subagents:** PM / SWE / QA, and later an on-call responder as appropriate.

Development coding agents are distinct from the LangGraph workflow **inside** the job-search application.

## 9. Course final-project coverage checklist

The course grading rubric previously discussed includes these 12 areas. The implementation should produce explicit evidence for each:

| # | Requirement | Planned evidence |
|---|---|---|
| 1 | Problem description | This specification, clear user problem and measurable outcomes |
| 2 | Product specification and public task tracker | `plan.md`, GitHub Issues with acceptance criteria and agent task references |
| 3 | Agent team specification | Documented PM/SWE/QA roles, handoffs and review process |
| 4 | Context management | `AGENTS.md` and modular project documentation |
| 5 | Full-stack app | Working frontend, backend, database; one-command local start |
| 6 | Testing | Unit and integration tests (plus frontend tests as useful) |
| 7 | Containerization | Docker Compose for app and database |
| 8 | Deployment | Public working demo URL |
| 9 | CI/CD | Tests, automatic development deploy, manual production promotion, rollback plan |
| 10 | Observability | Correlated logs, metrics and traces with a viewable interface |
| 11 | User-impact alert | Demonstrable alert triggered by an application failure affecting users |
| 12 | On-call agent | Documented, demonstrable agent response to alert and safe remediation workflow |

Aim for credible end-to-end coverage of all criteria, without overengineering. Peer review of three projects is also required by the course and is a separate submission activity.

## 10. Quality, privacy, and safety principles

- Keep API keys and credentials out of source control, logs, and prompts wherever possible.
- Treat CVs, contact details, application histories, and job-source data as potentially sensitive.
- Preserve job-source attribution and comply with API terms, rate limits, and robots/site restrictions where applicable.
- Do not fabricate job listings, source URLs, job requirements, or candidate qualifications.
- Make model assessments explainable and label uncertainty.
- Avoid unreviewed external actions: no automatic applications, outreach, or consequential account changes.
- Keep LLM spending bounded; monitor token usage and costs. ChatGPT/Codex subscriptions do not include OpenAI API credits.
- Prefer explicit rules, structured outputs, deterministic checks, and tests over relying solely on model confidence.

## 11. Decisions still open

1. **Job data source(s):** Find legitimate APIs/feeds with adequate coverage for target roles and locations; verify current access and limits.
2. **Frontend:** Choose a practical web framework for the course's frontend/testing requirements.
3. **Profile input:** CV upload, manually editable profile, or both.
4. **Matching:** Define scoring criteria, hard filters versus soft preferences, and evidence requirements.
5. **Search controls:** Keywords, countries, remote options, languages, seniority, freshness.
6. **Database schema:** Jobs, sources, candidate profile, runs, assessments, user decisions, application status.
7. **Vector retrieval:** Determine whether pgvector materially improves CV/profile evidence retrieval in the MVP.
8. **Hosting and monitoring:** Select affordable services that can meet deployment and observability criteria.
9. **Budget:** Confirm OpenAI API spend and Codex usage constraints before implementation.
10. **MVP milestones:** Convert acceptance criteria into small GitHub Issues.

## 12. Suggested implementation milestones

**Milestone 0 — Specification:** Finalize this plan, choose the first job source, define measurable success and acceptance criteria.

**Milestone 1 — Foundation:** Repository, `AGENTS.md`, agent roles, task tracker, FastAPI skeleton, frontend skeleton, database, local startup.

**Milestone 2 — First working search:** Manual Find Jobs action, one supported source, deduplication, persistence, basic results UI.

**Milestone 3 — AI analysis and matching:** LangChain structured extraction, candidate profile, evidence-based matching, LangGraph state/routing, failure handling, tests.

**Milestone 4 — User review:** Ranking, filters, save/dismiss/review actions, basic usability improvements.

**Milestone 5 — Production readiness:** Docker Compose, tests, public deployment, GitHub Actions, staging/production workflow.

**Milestone 6 — Observability and response:** OpenTelemetry, correlated telemetry dashboard, user-impact alert, on-call agent demonstration, grading evidence.

**Milestone 7 — Optional personal-use features:** Daily scheduling, company research, application tracker and application drafts.

## 13. Immediate next step

**Review and refine the specification before spending Codex credits.** Start by selecting one permitted job source and a small, realistic search scope. Then create the project repository, `AGENTS.md`, and the first GitHub Issues, and give Codex one focused implementation task.

---

**Reference reading (course articles supplied by the user):**

1. https://aishippingblog.com/p/ai-native-development-specifications
2. https://aishippingblog.com/p/build-and-ship-a-full-stack-app-with
3. https://aishippingblog.com/p/deploy-a-full-stack-app-with-ai-coding
4. https://aishippingblog.com/p/devops-and-observability-for-an-ai
5. https://aishippingblog.com/p/coding-agent-building-blocks-reusable
