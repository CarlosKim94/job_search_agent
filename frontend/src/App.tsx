import { useRef, useState, type FormEvent } from "react";
import { postSearchRun, type SearchRunResponse } from "./searchApi";

function safeHttpUrl(value: unknown): string | null {
  if (typeof value !== "string") return null;
  try {
    const url = new URL(value);
    return url.protocol === "http:" || url.protocol === "https:" ? url.href : null;
  } catch {
    return null;
  }
}

function text(value: unknown): string | null {
  if (typeof value === "string" && value.trim()) return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  return null;
}

export function SearchResults({ response }: { response: SearchRunResponse }) {
  if (!response.results.length) return <p>No results found for this search.</p>;
  return (
    <ol aria-label="Search results">
      {response.results.map((result, index) => {
        const listing = result.listing ?? {};
        const title = text(listing.title) ?? "Untitled listing";
        const postingUrl = safeHttpUrl(listing.original_url ?? listing.url);
        const criteria = result.requirements?.criteria ?? [];
        const reasons = result.eligibility?.reasons ?? [];
        const match = result.matching;
        return (
          <li key={`${text(listing.source_id) ?? title}-${index}`}>
            <article aria-labelledby={`result-title-${index}`}>
              <h3 id={`result-title-${index}`}>{title}</h3>
              {(text(listing.company_name) ?? text(listing.company)) && <p>Company: {text(listing.company_name) ?? text(listing.company)}</p>}
              {text(listing.location) && <p>Location: {text(listing.location)}</p>}
              {text(listing.source) && <p>Source: {text(listing.source)}</p>}
              {postingUrl ? <p><a href={postingUrl} target="_blank" rel="noopener noreferrer">View original posting</a></p> : <p>Original posting link unavailable.</p>}
              <p>Workflow status: <strong>{result.status}</strong></p>
              {match ? <p>Semantic match: <strong>{match.outcome}</strong>{match.score != null ? ` · Score: ${match.score}` : ""}</p> : result.status === "excluded" ? <p>Semantic match: not assessed (eligibility exclusion).</p> : <p>Semantic match: unavailable.</p>}
              {criteria.length > 0 && <section aria-label="Requirements">
                <h4>Requirements</h4>
                <ul>{criteria.map((criterion, criterionIndex) => <li key={criterionIndex}>
                  <span>{text(criterion.category) ?? "Requirement"}: {text(criterion.value) ?? "Value unavailable"} (provenance: {criterion.provenance})</span>
                  {criterion.evidence?.map((evidence, evidenceIndex) => evidence.text ? <p key={evidenceIndex}>Evidence: {evidence.text}</p> : null)}
                </li>)}</ul>
              </section>}
              {match?.criteria?.some((criterion) => criterion.supporting_evidence?.length || criterion.job_evidence?.length || criterion.missing_evidence?.length || criterion.conflicting_evidence?.length) && <section aria-label="Assessment details">
                <h4>Assessment details</h4>
                <ul>{match.criteria.map((criterion, criterionIndex) => <li key={criterionIndex}>
                  {text(criterion.category) ?? "Criterion"}: {text(criterion.status) ?? "unknown"}
                  {[...(criterion.supporting_evidence ?? []).map((item) => `${item.field}: ${String(item.value)}`), ...(criterion.conflicting_evidence ?? []).map((item) => `${item.field}: ${String(item.value)}`), ...(criterion.missing_evidence ?? [])].map((item, i) => <p key={i}>{item}</p>)}
                  {criterion.job_evidence?.map((item, i) => item.text ? <p key={`job-${i}`}>Evidence: {item.text}</p> : null)}
                </li>)}</ul>
              </section>}
              {match?.uncertainty && <p>Assessment uncertainty: some evidence is incomplete or inferred.</p>}
              {reasons.length > 0 && <section aria-label="Eligibility explanation"><h4>Eligibility explanation (available for this run)</h4><ul>{reasons.map((reason, i) => <li key={i}>{reason}</li>)}</ul></section>}
            </article>
          </li>
        );
      })}
    </ol>
  );
}

export function SearchRunState({ loading, notice, error, response }: { loading: boolean; notice: string; error: string | null; response: SearchRunResponse | null }) {
  return <>
    <p role="status" aria-live="polite">{loading ? "Searching listings…" : notice}</p>
    {error && <p role="alert">{error}</p>}
    {response && <SearchResults response={response} />}
  </>;
}

export interface SearchSubmissionState {
  apiBaseUrl: string;
  keywords: string;
  location: string;
  inFlight: { current: boolean };
  setLoading: (value: boolean) => void;
  setResponse: (value: SearchRunResponse | null) => void;
  setError: (value: string | null) => void;
  setNotice: (value: string) => void;
}

export async function submitSearch(event: Pick<FormEvent<HTMLFormElement>, "preventDefault">, state: SearchSubmissionState): Promise<void> {
  event.preventDefault();
  const apiBaseUrl = state.apiBaseUrl.trim();
  const keyword = state.keywords.trim();
  if (state.inFlight.current || !apiBaseUrl || !keyword) return;
  state.inFlight.current = true;
  state.setLoading(true);
  state.setResponse(null);
  state.setError(null);
  state.setNotice("Searching listings…");
  try {
    const result = await postSearchRun(apiBaseUrl, { keywords: [keyword], region: state.location.trim() });
    state.setResponse(result);
    if (result.status === "failed") {
      state.setError(`The search could not be completed (${result.failure_reason ?? "search_failed"}). Partial results are shown below when available.`);
      state.setNotice("Search finished with a failure.");
    } else {
      state.setNotice(`Search completed. ${result.results.length} results found.`);
    }
  } catch {
    state.setError("The search could not be completed. Check the API connection and try again.");
    state.setNotice("Search failed.");
  } finally {
    state.inFlight.current = false;
    state.setLoading(false);
  }
}

export function App() {
  const apiBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim() ?? "";
  const [keywords, setKeywords] = useState("");
  const [location, setLocation] = useState("");
  const [loading, setLoading] = useState(false);
  const [response, setResponse] = useState<SearchRunResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const inFlight = useRef(false);
  const configured = Boolean(apiBaseUrl);

  return <>
    <header><nav aria-label="Primary navigation"><a href="#home">Personal AI Job Search Agent</a><a href="#find-jobs">Find jobs</a></nav></header>
    <main id="home">
      <section aria-labelledby="page-title"><h1 id="page-title">Find your next opportunity</h1><p>Search permitted job listings and review explainable recommendations.</p></section>
      <section id="find-jobs" aria-labelledby="search-title">
        <h2 id="search-title">Start a job search</h2>
        {!configured && <p role="status">API endpoint not configured. Set VITE_API_BASE_URL in frontend/.env.local to enable search.</p>}
        <form onSubmit={(event) => { void submitSearch(event, { apiBaseUrl, keywords, location, inFlight, setLoading, setResponse, setError, setNotice }); }}>
          <label htmlFor="keywords">Keywords</label><input id="keywords" name="keywords" required value={keywords} onChange={(event) => setKeywords(event.target.value)} />
          <label htmlFor="location">Location (optional)</label><input id="location" name="location" value={location} onChange={(event) => setLocation(event.target.value)} />
          <button type="submit" disabled={!configured || loading || !keywords.trim()}>{loading ? "Searching…" : "Find Jobs"}</button>
        </form>
        <SearchRunState loading={loading} notice={notice} error={error} response={response} />
      </section>
    </main>
  </>;
}
