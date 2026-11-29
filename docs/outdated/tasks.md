# Personal AI Job Search Agent — Backlog

Tasks are ordered roughly by dependency and should be completed one at a time. Each task includes enough context to be handed off independently. The MVP uses Python, FastAPI, LangChain, LangGraph, React, TypeScript, Vite, and PostgreSQL; keep local services and dependencies minimal to conserve laptop disk space.

## 1. Create an empty project with a passing test
Goal: Establish a minimal project structure for the job search application and prove the test setup works.
Description: Create separate backend and frontend directories for a Python/FastAPI API and a React/TypeScript/Vite client, with only the minimum configuration needed to run each. Add one trivial passing backend test and one trivial passing frontend test, and document the commands to run them; do not add product features or database services in this task.

## 2. Document project conventions and agent roles
Goal: Give contributors and coding agents concise instructions for working safely and consistently in the repository.
Description: Add an `AGENTS.md` describing the project purpose, selected stack, directory layout, setup and verification commands, coding conventions, and privacy requirements for CVs and credentials. Include the planned Product Manager, Software Engineer, and QA responsibilities and handoff expectations without introducing implementation code.

## 3. Select and document the first job source
Goal: Choose one permitted source that can return relevant job listings for the initial Netherlands and Germany search scope.
Description: Compare accessible APIs or feeds for coverage, terms of use, rate limits, required credentials, and implementation effort. Record the selected source, its limitations, sample response fields, and a small initial search scope in a source decision document; do not scrape restricted sites.

## 4. Define the MVP search and profile requirements
Goal: Turn the draft product scope into concrete user inputs and observable outcomes.
Description: Specify the initial profile fields, search preferences, result states, and expected behavior for Find Jobs, including location, remote work, role keywords, seniority, and language preferences. Clarify which profile-input method is in the MVP and define acceptance checks that can be reviewed without relying on model confidence.

## 5. Create the FastAPI application skeleton
Goal: Provide a small API service that starts locally and exposes a health endpoint.
Description: Build the backend application using FastAPI with a clear application entry point, configuration handling, and a health route suitable for local checks and deployment health probes. Keep business logic out of the route and preserve the existing passing backend test.

## 6. Create the React dashboard skeleton
Goal: Provide a browser interface that can call the backend and present the job-search workflow.
Description: Build the React, TypeScript, and Vite client with a simple page shell, accessible navigation or heading structure, and a visible Find Jobs control. Add a frontend test for the initial page and configure the API base URL through environment configuration rather than hardcoding a deployed address.

## 7. Add minimal PostgreSQL local development support
Goal: Make a local PostgreSQL database available for development without adding unrelated services.
Description: Add the PostgreSQL service and environment-based connection configuration needed by the application, using Docker Compose if that is the simplest repeatable setup. Document how to start and stop the database and how to preserve or back up its data; do not add Redis, a queue, pgvector, or observability containers.

## 8. Define and create the initial database schema
Goal: Persist job listings, search runs, assessments, and user review decisions in PostgreSQL.
Description: Define the minimum relational entities and relationships needed to retain source attribution, original URLs, timestamps, structured analysis, match results, and review status. Add versioned migrations and a concise schema document, avoiding fields for later application tracking unless needed by the MVP.

## 9. Implement profile and search preference storage
Goal: Let the user save and retrieve the candidate information used for matching.
Description: Add backend data structures and API operations for one candidate profile and its search preferences, including skills, experience, languages, locations, and work arrangement. Validate inputs and avoid logging or returning sensitive profile contents in diagnostic messages.

## 10. Implement the first job-source client
Goal: Retrieve real job listings from the source selected for the MVP.
Description: Create a backend integration that sends the documented search parameters to the selected permitted API or feed and maps responses into an internal listing format. Handle source errors and rate limits clearly, preserve source attribution and original links, and cover the mapping and error behavior with focused tests.

## 11. Normalize and deduplicate job listings
Goal: Store a single canonical record when the same listing appears more than once.
Description: Define deterministic normalization and deduplication rules using stable source identifiers where available and carefully chosen fallback fields otherwise. Preserve the canonical source URL and first/last-seen timestamps, and test duplicates as well as distinct listings with similar titles.

## 12. Define the structured job-requirements schema
Goal: Specify a validated representation of the job facts used by matching.
Description: Create a typed schema for role, location, seniority, skills, experience, language, work arrangement, and other eligibility criteria. Each extracted criterion must indicate whether it is explicit, inferred, or unknown and retain supporting text or provenance; test valid and invalid examples without calling an LLM.

## 13. Implement LLM-based job analysis
Goal: Extract structured requirements from a job description using the configured LLM API.
Description: Use LangChain structured output to populate the requirements schema and retain evidence from the posting for each claim. Treat absent or ambiguous information as unknown, validate model output, bound retries, and ensure prompts and logs do not expose candidate data unnecessarily.

## 14. Implement deterministic eligibility checks
Goal: Apply clear user constraints consistently before or alongside semantic matching.
Description: Compare explicit job requirements with the candidate's stated preferences and capabilities for rules such as location, work arrangement, and required language. Return suitable, excluded, or uncertain outcomes with reasons, and never convert missing profile or job information into an assumed fact.

## 15. Implement evidence-based candidate matching
Goal: Assess semantic fit between a job and candidate profile with explainable evidence.
Description: Use LangChain and the configured LLM to compare job requirements with the candidate's profile and return supporting evidence, gaps, uncertainty, and a bounded score or category. Keep hard eligibility decisions in deterministic code and validate the assessment structure before it can be persisted.

## 16. Orchestrate the search with LangGraph
Goal: Run discovery, analysis, matching, routing, and persistence as a bounded workflow.
Description: Define a typed workflow state and LangGraph nodes for the search steps, including conditional handling for excluded, uncertain, successful, and failed jobs. Add bounded retries for recoverable errors and make terminal failures visible to the API caller; do not introduce multiple LLM agents.

## 17. Implement the manual Find Jobs API flow
Goal: Let the frontend start a search and receive its results and status.
Description: Add an API operation that accepts the configured search scope, starts the LangGraph workflow, and returns a search-run identifier and a clear result or progress response. Validate inputs, report failures without hanging, and test the API boundary with a controlled source and model rather than requiring paid external calls.

## 18. Persist listings, assessments, and review states
Goal: Keep search results available across application restarts.
Description: Connect the workflow to PostgreSQL so it saves deduplicated listings, structured requirements, match assessments, run status, and user review decisions. Make repeated saves idempotent and test persistence and retrieval using a disposable test database or isolated test configuration.

## 19. Build the results dashboard
Goal: Show useful search results with original links and evidence-based explanations.
Description: Connect the React dashboard to the backend and display role, company, location, source, original listing link, match outcome, evidence, missing information, and uncertainty. Include loading, empty, and error states, and ensure the interface distinguishes explicit requirements from inferences and unknowns.

## 20. Add result review actions and filters
Goal: Let the user organize search results and focus on relevant opportunities.
Description: Add save, dismiss, and manual-review actions that persist through the API, plus basic filters for outcome, location, or other agreed MVP preferences. Make each action keyboard accessible and verify that the displayed state updates after the backend confirms the change.

## 21. Add one-command local application startup
Goal: Start the frontend, backend, and PostgreSQL locally using a documented command.
Description: Complete the minimal Docker Compose and development configuration needed to start the MVP and wait for the database before the backend connects. Document startup, shutdown, environment setup, and persistent-data handling; avoid adding optional services that increase disk use.

## 22. Add continuous integration checks
Goal: Run backend and frontend quality checks automatically on repository changes.
Description: Configure GitHub Actions to install dependencies and run the existing backend and frontend tests and basic static checks. Keep workflow permissions and secrets minimal, and ensure CI does not call paid LLM APIs or require personal CV data.

## 23. Choose and configure an affordable hosting target
Goal: Select a deployment platform that can host the MVP within the project's budget and course needs.
Description: Compare hosting options for the Python API, static frontend, PostgreSQL, secrets, and expected free or low-cost limits. Record the selected deployment shape, costs and constraints, and a rollback approach before adding provider-specific deployment configuration.

## 24. Deploy a working MVP demonstration
Goal: Make the MVP accessible at a stable public demo URL.
Description: Deploy the frontend and backend with a managed PostgreSQL database, configure secrets outside source control, and verify the health endpoint and a complete search flow using permitted source access. Document the demo URL, deployment steps, and known limits without enabling automatic applications or outreach.

## 25. Add privacy-conscious application telemetry
Goal: Trace user-impacting search requests across the API and workflow without exposing sensitive data.
Description: Instrument the FastAPI request and LangGraph workflow with OpenTelemetry context propagation and useful error, latency, and outcome signals. Exclude CV text, contact details, credentials, and full job-description contents from telemetry, and document how to inspect the captured signals.

## 26. Provide a telemetry dashboard and user-impact alert
Goal: Demonstrate application health and notify when a failure affects searches.
Description: Select a hosted or temporary lightweight dashboard and connect the MVP's traces, metrics, or logs so a reviewer can inspect request outcomes and errors. Configure and document one actionable alert for a user-impacting failure, keeping a full local Grafana/Prometheus/Loki/Tempo stack out of the default laptop setup unless the demonstration requires it.

## 27. Document the on-call agent response workflow
Goal: Demonstrate how an alert can lead to a safe, reviewable investigation and fix proposal.
Description: Write a runbook describing how an on-call coding agent receives an alert, gathers relevant redacted evidence, reproduces the issue, proposes a focused change, and verifies it before deployment. Include human review and rollback steps, and demonstrate the workflow with a non-destructive test incident.

## 28. Assemble course evidence and peer-review checklist
Goal: Make the final project and its course requirements easy to assess.
Description: Collect links and concise evidence for the specification, task tracker, agent roles, working full-stack app, tests, container setup, deployment, CI/CD, observability, alert, and on-call response. Add a separate checklist for the three required peer reviews so they are not confused with application features.
