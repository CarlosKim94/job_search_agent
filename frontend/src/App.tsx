import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { getSearchRun, isPublicRunId, postSearchRun, putReviewDecision, type ReviewAction, type ReviewStatus, type SearchRunResponse } from "./searchApi";

export const LATEST_RUN_STORAGE_KEY = "job-search-agent-latest-run";

export async function restoreLatestSearch(apiBaseUrl: string, storage: Pick<Storage, "getItem" | "setItem" | "removeItem">): Promise<SearchRunResponse | null> {
  let stored: string | null;
  try { stored = storage.getItem(LATEST_RUN_STORAGE_KEY); } catch { return null; }
  if (!isPublicRunId(stored)) {
    if (stored !== null) { try { storage.removeItem(LATEST_RUN_STORAGE_KEY); } catch { /* storage can be unavailable */ } }
    return null;
  }
  try {
    const run = await getSearchRun(apiBaseUrl, stored);
    if (run.run_id !== stored || !Array.isArray(run.results)) throw new Error("run_invalid");
    return {
      run_id: run.run_id,
      status: run.status,
      results: run.results.map((result) => ({
        listing: result.listing,
        status: "suitable",
        requirements: { criteria: result.requirements.map((requirement) => ({ category: requirement.category ?? undefined, value: requirement.requirement_text, provenance: requirement.provenance, evidence: [] })) },
        matching: { outcome: result.match_outcome, score: result.score, uncertainty: result.match_outcome === "unknown", criteria: [] },
        persisted_ref: "durable",
        review_status: result.review_status,
      })),
      eligibility_explanations_available: false,
    };
  } catch {
    try { storage.removeItem(LATEST_RUN_STORAGE_KEY); } catch { /* storage can be unavailable */ }
    return null;
  }
}

function normalizedLocation(value: unknown): string {
  return typeof value === "string" ? value.trim().replace(/\s+/g, " ").toLowerCase() : "";
}

export function filterSearchResults(results: SearchRunResponse["results"], outcome: string, location: string) {
  return results.filter((result) => {
    const matchOutcome = result.matching?.outcome ?? "not_assessed";
    const resultLocation = normalizedLocation(result.listing?.location) || "location_unavailable";
    return (outcome === "all" || matchOutcome === outcome) && (location === "all" || resultLocation === location);
  });
}

export interface ReviewSubmissionState {
  apiBaseUrl: string;
  source: string;
  sourceListingId: string;
  action: ReviewAction;
  setPending: (value: boolean) => void;
  setStatus: (value: ReviewStatus) => void;
  setError: (value: string | null) => void;
}

export async function submitReviewAction(state: ReviewSubmissionState): Promise<void> {
  state.setPending(true);
  state.setError(null);
  try {
    const result = await putReviewDecision(state.apiBaseUrl, state.source, state.sourceListingId, state.action);
    if (result.source !== state.source || result.source_listing_id !== state.sourceListingId || result.status !== state.action) throw new Error("review_confirmation_invalid");
    state.setStatus(result.status);
  } catch {
    state.setError("Could not update review status. Please try again.");
  } finally {
    state.setPending(false);
  }
}

export function ReviewActionButtons({ pending, disabled = false, onAction }: { pending: boolean; disabled?: boolean; onAction: (action: ReviewAction) => void }) {
  return <div className="review-actions">
    {(["saved", "dismissed", "manual_review"] as const).map((action) => <button key={action} type="button" disabled={pending || disabled} onClick={() => onAction(action)}>{action === "manual_review" ? "Manual review" : action === "saved" ? "Save" : "Dismiss"}</button>)}
  </div>;
}

export function ResultFilterControls({
  outcome,
  location,
  locations,
  onOutcomeChange,
  onLocationChange,
  onClear,
}: {
  outcome: string;
  location: string;
  locations: [string, string][];
  onOutcomeChange: (value: string) => void;
  onLocationChange: (value: string) => void;
  onClear: () => void;
}) {
  const hasFilters = outcome !== "all" || location !== "all";
  return <section className="result-filters" aria-label="Result filters">
    <label htmlFor="outcome-filter">Outcome</label>
    <select id="outcome-filter" value={outcome} onChange={(event) => onOutcomeChange(event.target.value)}>
      <option value="all">All</option><option value="match">Match</option><option value="partial_match">Partial match</option><option value="no_match">No match</option><option value="unknown">Unknown</option><option value="not_assessed">Not assessed</option>
    </select>
    <label htmlFor="location-filter">Location</label>
    <select id="location-filter" value={location} onChange={(event) => onLocationChange(event.target.value)}>
      <option value="all">All</option>
      {locations.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
    </select>
    {hasFilters && <button type="button" onClick={onClear}>Clear filters</button>}
  </section>;
}

export function FilteredResults({ total, visible, children }: { total: number; visible: number; children: ReactNode }) {
  if (total === 0) return <p>No results found for this search.</p>;
  if (visible === 0) return <p role="status">No results match the selected filters.</p>;
  return <>{children}</>;
}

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

export function SearchResults({ response, apiBaseUrl = "" }: { response: SearchRunResponse; apiBaseUrl?: string }) {
  const [outcomeFilter, setOutcomeFilter] = useState("all");
  const [locationFilter, setLocationFilter] = useState("all");
  const [reviews, setReviews] = useState<Record<string, ReviewStatus>>({});
  const [pending, setPending] = useState<Record<string, boolean>>({});
  const [reviewErrors, setReviewErrors] = useState<Record<string, string>>({});
  const locations = new Map<string, string>();
  for (const result of response.results) {
    const location = typeof result.listing?.location === "string" ? result.listing.location.trim().replace(/\s+/g, " ") : "";
    const value = normalizedLocation(location) || "location_unavailable";
    if (!locations.has(value)) locations.set(value, location || "Location unavailable");
  }
  const filtered = filterSearchResults(response.results, outcomeFilter, locationFilter);
  const onReview = async (source: string, sourceListingId: string, status: ReviewAction, key: string) => {
    if (!apiBaseUrl || pending[key]) return;
    await submitReviewAction({
      apiBaseUrl, source, sourceListingId, action: status,
      setPending: (value) => setPending((current) => ({ ...current, [key]: value })),
      setStatus: (value) => setReviews((current) => ({ ...current, [key]: value })),
      setError: (value) => setReviewErrors((current) => ({ ...current, [key]: value ?? "" })),
    });
  };
  if (!response.results.length) return <p>No results found for this search.</p>;
  return (
    <>
      <ResultFilterControls outcome={outcomeFilter} location={locationFilter} locations={[...locations]} onOutcomeChange={setOutcomeFilter} onLocationChange={setLocationFilter} onClear={() => { setOutcomeFilter("all"); setLocationFilter("all"); }} />
      <FilteredResults total={response.results.length} visible={filtered.length}>
    <ol className="results-list" aria-label="Search results">
      {filtered.map((result, index) => {
        const listing = result.listing ?? {};
        const title = text(listing.title) ?? "Untitled listing";
        const postingUrl = safeHttpUrl(listing.original_url ?? listing.url);
        const criteria = result.requirements?.criteria ?? [];
        const reasons = result.eligibility?.reasons ?? [];
        const match = result.matching;
        const source = text(listing.source);
        const sourceListingId = text(listing.source_listing_id);
        const durable = Boolean(result.persisted_ref && source && sourceListingId);
        const reviewKey = `${source ?? ""}\u0000${sourceListingId ?? ""}`;
        const reviewStatus = reviews[reviewKey] ?? result.review_status ?? (durable ? "unreviewed" : null);
        return (
          <li key={`${text(listing.source_id) ?? title}-${index}`}>
            <article className="job-card" aria-labelledby={`result-title-${index}`}>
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
              {durable && <section aria-label="Review status"><h4>Review status</h4><p role="status" aria-live="polite">{pending[reviewKey] ? "Updating review status…" : `Current status: ${reviewStatus}`}</p>
                <ReviewActionButtons pending={Boolean(pending[reviewKey])} disabled={!apiBaseUrl} onAction={(action) => { void onReview(source!, sourceListingId!, action, reviewKey); }} />
                {reviewErrors[reviewKey] && <p role="alert">{reviewErrors[reviewKey]}</p>}</section>}
              {(result.status === "excluded" || result.status === "uncertain") && <p>Eligibility status and reasons are available only in this response; they are not saved and cannot be recovered after reload.</p>}
            </article>
          </li>
        );
      })}
    </ol>
      </FilteredResults>
    </>
  );
}

export function SearchRunState({ loading, notice, error, response, apiBaseUrl = "" }: { loading: boolean; notice: string; error: string | null; response: SearchRunResponse | null; apiBaseUrl?: string }) {
  return <div className="search-run-state">
    {(loading || notice) && <p className="status-message" role="status" aria-live="polite">{loading ? "Searching listings…" : notice}</p>}
    {error && <p className="error-message" role="alert">{error}</p>}
    {response?.eligibility_explanations_available === false && <p className="status-message" role="status">Eligibility explanations for excluded or uncertain listings are not stored and cannot be recovered after reload.</p>}
    {response && <SearchResults key={response.run_id} response={response} apiBaseUrl={apiBaseUrl} />}
  </div>;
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
  onSuccess?: (response: SearchRunResponse) => void;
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
    state.onSuccess?.(result);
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

type LanguageProficiency = "native" | "A1" | "A2" | "B1" | "B2" | "C1" | "C2";
type WorkArrangement = "any" | "remote" | "hybrid" | "on_site";
type EditableProfile = {
  name: string;
  headline: string;
  skills: string;
  experienceYears: string;
  languages: { language: string; proficiency: LanguageProficiency }[];
  preferredLocations: string;
  workArrangement: WorkArrangement;
  languagePolicy: "manual_review" | "exclude";
};

const PROFILE_META_KEY = "job-search-agent-profile-meta";
const EMPTY_PROFILE: EditableProfile = {
  name: "",
  headline: "",
  skills: "",
  experienceYears: "0",
  languages: [],
  preferredLocations: "Netherlands, Germany",
  workArrangement: "any",
  languagePolicy: "manual_review",
};

function readProfileMeta(): Pick<EditableProfile, "name" | "headline" | "languagePolicy"> {
  if (typeof window === "undefined") return { name: "", headline: "", languagePolicy: "manual_review" };
  try {
    const value = JSON.parse(window.localStorage.getItem(PROFILE_META_KEY) ?? "null") as Partial<EditableProfile> | null;
    return {
      name: typeof value?.name === "string" ? value.name : "",
      headline: typeof value?.headline === "string" ? value.headline : "",
      languagePolicy: value?.languagePolicy === "exclude" ? "exclude" : "manual_review",
    };
  } catch {
    return { name: "", headline: "", languagePolicy: "manual_review" };
  }
}

function profileFromApi(value: unknown, current: EditableProfile): EditableProfile {
  if (!value || typeof value !== "object") return current;
  const profile = value as Record<string, unknown>;
  const languages = Array.isArray(profile.languages) ? profile.languages.flatMap((item) => {
    if (!item || typeof item !== "object") return [];
    const row = item as Record<string, unknown>;
    if (typeof row.language !== "string") return [];
    const proficiency = ["native", "A1", "A2", "B1", "B2", "C1", "C2"].includes(String(row.proficiency)) ? row.proficiency as LanguageProficiency : "A1";
    return [{ language: row.language, proficiency }];
  }) : current.languages;
  return {
    ...current,
    skills: Array.isArray(profile.skills) ? profile.skills.filter((skill): skill is string => typeof skill === "string").join(", ") : current.skills,
    experienceYears: typeof profile.experience_years === "number" ? String(profile.experience_years) : current.experienceYears,
    languages,
    preferredLocations: Array.isArray(profile.preferred_locations) ? profile.preferred_locations.filter((location): location is string => typeof location === "string").join(", ") : current.preferredLocations,
    workArrangement: ["any", "remote", "hybrid", "on_site"].includes(String(profile.work_arrangement)) ? profile.work_arrangement as WorkArrangement : current.workArrangement,
  };
}

export function App() {
  const apiBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim() ?? "";
  const [keywords, setKeywords] = useState("");
  const [location, setLocation] = useState("");
  const [loading, setLoading] = useState(false);
  const [response, setResponse] = useState<SearchRunResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const [restored, setRestored] = useState(false);
  const [profile, setProfile] = useState<EditableProfile>(() => ({ ...EMPTY_PROFILE, ...readProfileMeta() }));
  const [profileLoading, setProfileLoading] = useState(false);
  const [profileSaving, setProfileSaving] = useState(false);
  const [profileNotice, setProfileNotice] = useState("");
  const [profileError, setProfileError] = useState<string | null>(null);
  const inFlight = useRef(false);
  const configured = Boolean(apiBaseUrl);

  useEffect(() => {
    if (!configured || typeof window === "undefined") return;
    let active = true;
    let storage: Storage;
    try { storage = window.sessionStorage; } catch { return; }
    void restoreLatestSearch(apiBaseUrl, storage).then((storedResponse) => {
      if (!active || !storedResponse) return;
      setResponse(storedResponse);
      setRestored(true);
      setNotice("Restored the latest saved search from this session.");
    });
    return () => { active = false; };
  }, [apiBaseUrl, configured]);

  useEffect(() => {
    if (!configured) return;
    let active = true;
    setProfileLoading(true);
    setProfileError(null);
    void fetch(`${apiBaseUrl.replace(/\/+$/, "")}/profile`)
      .then(async (result) => {
        if (result.status === 404) return null;
        if (!result.ok) throw new Error("profile_load_failed");
        return result.json() as Promise<unknown>;
      })
      .then((value) => {
        if (!active) return;
        if (value) {
          setProfile((current) => profileFromApi(value, current));
          setProfileNotice("Saved profile loaded.");
        } else {
          setProfileNotice("Add your skills and preferences to tailor your search.");
        }
      })
      .catch(() => { if (active) setProfileError("Could not load the saved profile. You can still edit and save it."); })
      .finally(() => { if (active) setProfileLoading(false); });
    return () => { active = false; };
  }, [apiBaseUrl, configured]);

  const updateProfile = <K extends keyof EditableProfile>(key: K, value: EditableProfile[K]) => {
    setProfile((current) => ({ ...current, [key]: value }));
  };

  const saveProfile = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!configured || profileSaving) return;
    const experienceYears = Number(profile.experienceYears);
    if (!Number.isFinite(experienceYears) || experienceYears < 0) {
      setProfileError("Enter a non-negative number of years of experience.");
      return;
    }
    const payload = {
      skills: profile.skills.split(",").map((skill) => skill.trim()).filter(Boolean),
      experience_years: experienceYears,
      languages: profile.languages.map((item) => ({ language: item.language.trim(), proficiency: item.proficiency })).filter((item) => item.language),
      preferred_locations: profile.preferredLocations.split(",").map((item) => item.trim()).filter(Boolean),
      work_arrangement: profile.workArrangement,
    };
    setProfileSaving(true);
    setProfileError(null);
    setProfileNotice("");
    try {
      const result = await fetch(`${apiBaseUrl.replace(/\/+$/, "")}/profile`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!result.ok) throw new Error("profile_save_failed");
      const saved = await result.json() as unknown;
      setProfile((current) => profileFromApi(saved, current));
      try {
        window.localStorage.setItem(PROFILE_META_KEY, JSON.stringify({ name: profile.name, headline: profile.headline, languagePolicy: profile.languagePolicy }));
      } catch { /* local profile labels are optional */ }
      setProfileNotice("Profile saved.");
    } catch {
      setProfileError("Could not save the profile. Check the API connection and try again.");
    } finally {
      setProfileSaving(false);
    }
  };

  return <div className="app-shell" id="home">
    <header className="site-header">
      <a className="brand" href="#home"><span className="brand-mark" aria-hidden="true">✳</span><span>PERSONAL AGENT</span></a>
      <a className="header-link" href="#find-jobs">Find jobs <span aria-hidden="true">↗</span></a>
    </header>
    <main className="dashboard">
      <section className="hero" aria-labelledby="page-title">
        <div><p className="eyebrow">A calmer way to search</p><h1 id="page-title">Job Search Agent</h1><p className="hero-copy">Find relevant roles, check the details, and understand why each one may fit.</p></div>
        <span className="local-pill"><span aria-hidden="true" /> Local workspace</span>
      </section>

      {!configured && <p className="config-message" role="status">API endpoint not configured. Set VITE_API_BASE_URL in frontend/.env.local to enable profile saving and search.</p>}

      <section className="panel profile-panel" aria-labelledby="profile-title">
        <div className="panel-heading"><div><p className="eyebrow">01 / Your background</p><h2 id="profile-title">Candidate profile</h2></div><span className="panel-note">{profileLoading ? "Loading profile…" : "Your details stay in this local app"}</span></div>
        <form className="profile-form" onSubmit={(event) => { void saveProfile(event); }}>
          <div className="form-grid two-columns">
            <label className="field"><span>Name</span><input autoComplete="name" value={profile.name} onChange={(event) => updateProfile("name", event.target.value)} placeholder="Your name" /></label>
            <label className="field"><span>Years of experience</span><input type="number" min="0" step="0.5" value={profile.experienceYears} onChange={(event) => updateProfile("experienceYears", event.target.value)} /></label>
          </div>
          <label className="field"><span>Headline</span><textarea rows={2} value={profile.headline} onChange={(event) => updateProfile("headline", event.target.value)} placeholder="A short description of your experience and direction" /></label>
          <label className="field"><span>Skills <small>(comma separated)</small></span><textarea rows={3} value={profile.skills} onChange={(event) => updateProfile("skills", event.target.value)} placeholder="Python, SQL, data analysis…" /></label>

          <div className="field language-field">
            <div className="field-heading"><span>Languages</span><button className="text-button" type="button" onClick={() => updateProfile("languages", [...profile.languages, { language: "", proficiency: "B1" }])}>+ Add language</button></div>
            {profile.languages.length === 0 && <p className="field-hint">Add the languages and levels you use professionally.</p>}
            {profile.languages.map((language, index) => <div className="language-row" key={index}>
              <input aria-label={`Language ${index + 1}`} value={language.language} onChange={(event) => updateProfile("languages", profile.languages.map((item, row) => row === index ? { ...item, language: event.target.value } : item))} placeholder="Language" />
              <select aria-label={`${language.language || `Language ${index + 1}`} level`} value={language.proficiency} onChange={(event) => updateProfile("languages", profile.languages.map((item, row) => row === index ? { ...item, proficiency: event.target.value as LanguageProficiency } : item))}>
                {["native", "A1", "A2", "B1", "B2", "C1", "C2"].map((level) => <option key={level} value={level}>{level === "native" ? "Native" : level}</option>)}
              </select>
              <button className="icon-button" type="button" aria-label={`Remove ${language.language || `language ${index + 1}`}`} onClick={() => updateProfile("languages", profile.languages.filter((_, row) => row !== index))}>×</button>
            </div>)}
          </div>

          <div className="section-divider" />
          <div className="panel-heading compact-heading"><div><p className="eyebrow">02 / Search preferences</p><h2>Set your boundaries</h2></div></div>
          <div className="form-grid two-columns">
            <label className="field"><span>Preferred locations <small>(comma separated)</small></span><input value={profile.preferredLocations} onChange={(event) => updateProfile("preferredLocations", event.target.value)} placeholder="Netherlands, Germany" /></label>
            <label className="field"><span>Work arrangement</span><select value={profile.workArrangement} onChange={(event) => updateProfile("workArrangement", event.target.value as WorkArrangement)}><option value="any">Any arrangement</option><option value="remote">Remote</option><option value="hybrid">Hybrid</option><option value="on_site">On-site</option></select></label>
          </div>
          <label className="field policy-field"><span>If a language requirement is not met</span><select value={profile.languagePolicy} onChange={(event) => updateProfile("languagePolicy", event.target.value as EditableProfile["languagePolicy"])}><option value="manual_review">Send to manual review</option><option value="exclude">Exclude</option></select><small>This preference is kept in this browser; the current API does not store it.</small></label>
          <div className="form-footer">
            <div>{profileNotice && <p className="success-message" role="status">{profileNotice}</p>}{profileError && <p className="error-message" role="alert">{profileError}</p>}</div>
            <button className="button button-secondary" type="submit" disabled={!configured || profileLoading || profileSaving}>{profileSaving ? "Saving…" : "Save profile"}<span aria-hidden="true">↗</span></button>
          </div>
        </form>
      </section>

      <section className="panel search-panel" id="find-jobs" aria-labelledby="search-title">
        <div className="panel-heading"><div><p className="eyebrow">03 / Find opportunities</p><h2 id="search-title">Run a search</h2></div><span className="step-number">03</span></div>
        <p className="panel-intro">Search permitted job listings and review explainable recommendations.</p>
        <form className="search-form" onSubmit={(event) => { void submitSearch(event, { apiBaseUrl, keywords, location, inFlight, setLoading, setResponse, setError, setNotice, onSuccess: (result) => {
          setRestored(false);
          try { if (isPublicRunId(result.run_id)) window.sessionStorage.setItem(LATEST_RUN_STORAGE_KEY, result.run_id); } catch { /* session storage can be unavailable */ }
        } }); }}>
          <label className="field"><span>Keywords</span><input id="keywords" name="keywords" required value={keywords} onChange={(event) => setKeywords(event.target.value)} placeholder="e.g. data scientist, ML engineer" /></label>
          <label className="field"><span>Location <small>(optional)</small></span><input id="location" name="location" value={location} onChange={(event) => setLocation(event.target.value)} placeholder="Use your preferred locations" /></label>
          <div className="search-footer"><p>Uses your saved profile to assess requirements.</p><button className="button button-primary" type="submit" disabled={!configured || loading || !keywords.trim()}>{loading ? "Searching…" : "Find jobs"}<span aria-hidden="true">↗</span></button></div>
        </form>
        {restored && response && <p className="status-message">Showing persisted results; eligibility explanations are unavailable after reload.</p>}
        <SearchRunState loading={loading} notice={notice} error={error} response={response} apiBaseUrl={apiBaseUrl} />
      </section>
      <footer className="page-footer"><span>PERSONAL AI JOB SEARCH AGENT</span><span>Evidence first. Your decision always.</span></footer>
    </main>
  </div>;
}
