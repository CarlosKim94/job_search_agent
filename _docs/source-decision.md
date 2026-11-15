# First job source decision

**Checked:** 2026-11-15  
**Initial search scope:** Netherlands and Germany; software engineering roles  
**Decision:** No source selected yet. Both candidates below have a material blocker to confirming the intended geographic scope and permitted access. Recheck the linked official documentation and availability before implementation.

## Candidates

| Source | Geographic and role coverage | Official access terms | Rate limits | Credentials and availability | Implementation effort | Decision |
| --- | --- | --- | --- | --- | --- | --- |
| Adzuna Job Search API | Its API documentation describes keyword and location searches and exposes a `{country}` path component. The current official API docs do not enumerate supported country codes or confirm Netherlands (`nl`) and Germany (`de`) coverage. Role coverage is keyword based, so software engineering queries are expressible; category support is also documented. | The API terms explicitly permit **personal job search**. The access method is the documented REST API. Adzuna requires attribution for published advertisements, and reserves discretion to suspend access. | The public terms do not state a numeric request limit. They say each account's plans and limits are shown in its account and may change. | Registration is required for `app_id` and `app_key`; Adzuna says registered users receive a free key immediately, without payment details, for evaluation. No project account or key is available to verify credentials or live results. | Low to moderate: documented HTTPS GET, JSON, pagination, query parameters, and a representative response. Requires secret configuration and attribution handling. | **Unavailable for selection pending confirmation** of NL and DE API coverage and account-level limits/availability. Personal-search terms are suitable, but country coverage is not established by the official API docs reviewed. |
| Bundesagentur für Arbeit Jobsuche API (as documented by bundesAPI) | Community documentation describes job title, location, and occupational-field filters for Germany. It does not cover the Netherlands. | The API documentation is maintained by bundesAPI, not the BA. The BA's official portal terms prohibit using unauthorized interfaces to read portal contents for data collection/analysis. An official response reproduced in a public information request says use beyond the BA's own mobile app, including in another application, is not allowed. Therefore these terms do not confirm permission for this project. | No published rate limit found in the official BA terms or community API docs. The bundesAPI GitHub organization currently states its API proxies are unavailable due to excessive use. | The community docs describe a static `X-API-Key` header. That is not evidence of BA authorization for this application. Proxy availability is explicitly unavailable; no independently authorized credential path was found. | Moderate: search and detail calls are documented, but unsupported authorization and uncertain schema/service availability make it unsuitable to implement. | **Unavailable for selection:** access for an independent app is not authorized by the BA terms reviewed, and the community proxy is unavailable. Do not use this API or scrape the BA portal. |

## Decision and proposed first search

No source meets all selection conditions today. Adzuna is the strongest candidate because its terms permit personal job search and it documents a search API, but its official API documentation does not establish that the `de` and `nl` country routes return listings. Its exact account limits and this project's credential availability also remain unverified. Confirm those items with the account and an authorized, low-volume request before selecting it. Do not assume availability from local Adzuna websites or third-party integrations.

If Adzuna coverage and account access are confirmed, start with one small search: country `nl`, keyword `software engineer`, location `Amsterdam`, one page of 20 results. Then repeat the same query for country `de`, location `Berlin`. This is a proposed validation scope, not a claim that either country route currently works. The documented search endpoint accepts country, page, `what`, `where`, and `results_per_page`; use the API response's original job URL and source ID for traceability.

## Representative documented Adzuna fields

The official search example documents a top-level `results` array. A job result can include `id`, `title`, `description` (only a snippet), `created`, `redirect_url`, `company.display_name`, `location.display_name` and `location.area`, `category.label` and `category.tag`, `salary_min`, `salary_max`, `salary_is_predicted`, `contract_type`, and `contract_time`. Treat absent values as unknown. Preserve `id`, `redirect_url`, and source attribution; do not treat a salary prediction as an employer-stated salary.

## Known limitations

- No listings have been fetched or validated; API runtime availability and NL/DE coverage remain unknown.
- Adzuna documents snippets rather than complete job descriptions in the search response. Requirement extraction may need the employer's original posting, subject to its terms and the employer site's permitted access method.
- Adzuna account-level rate limits can change. Keep initial polling low and follow the limits shown in the account.
- The BA search is Germany-only for this scope, has no confirmed authorized access for this project, and its community API proxy is unavailable. The BA's website terms prohibit unauthorized automated collection; do not scrape it.
- No automatic applications or outreach are in scope.

## Sources checked on 2026-11-15

### Adzuna (official)

- [API overview and credentials](https://developer.adzuna.com/overview) — API root, required `app_id` and `app_key`, registration, JSON responses.
- [Search ads](https://developer.adzuna.com/docs/search) — keyword and location search, sample fields, response example, and snippet limitation.
- [Interactive API reference](https://developer.adzuna.com/activedocs) — documented search endpoint and schemas; the rendered docs do not list country coverage or numeric rate limits.
- [API terms of service](https://developer.adzuna.com/docs/terms_of_service) — permitted personal job search, free evaluation key, account-specific and changeable limits, attribution, and suspension terms.

### Bundesagentur für Arbeit / bundesAPI

- [BA portal terms of use](https://www.arbeitsagentur.de/nutzungsbedingungen) — prohibit robots/spiders and unauthorized interfaces used to read portal contents for collection or analysis.
- [bundesAPI Jobsuche API documentation](https://github.com/bundesAPI/jobsuche-api) — community-maintained endpoint, filters, key header, and response fields; not an official BA authorization.
- [bundesAPI GitHub organization](https://github.com/bundesAPI) — currently states that its API proxies are unavailable due to excessive use.
- [BA response reproduced in the public information request](https://fragdenstaat.de/anfrage/logische-jobsuche-auf-der-seite-bundesagentur-fuer-arbeit-und-ueber-die-schnittstelle-bund-dev/) — reports that the BA makes the interface available for its own mobile apps and does not permit its use in another application. This corroborates the BA terms; it is not itself the API's official documentation.
