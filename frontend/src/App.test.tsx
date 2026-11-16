import { renderToStaticMarkup } from "react-dom/server";
import type { ReactElement } from "react";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App, filterSearchResults, FilteredResults, LATEST_RUN_STORAGE_KEY, restoreLatestSearch, ResultFilterControls, ReviewActionButtons, SearchResults, SearchRunState, submitReviewAction, submitSearch, type SearchSubmissionState, type ReviewSubmissionState } from "./App";
import type { ReviewAction, SearchRunResponse } from "./searchApi";

let mountedRoot: Root | null = null;
let mountedContainer: HTMLElement | null = null;

afterEach(async () => {
  if (mountedRoot) {
    await act(async () => mountedRoot?.unmount());
    mountedRoot = null;
  }
  mountedContainer?.remove();
  mountedContainer = null;
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

const response: SearchRunResponse = {
  run_id: "run-1", status: "completed", results: [{
    listing: { title: "Engineer", source: "Example Board", company: "Example Co", location: "Amsterdam", original_url: "https://jobs.example/1" },
    status: "suitable",
    requirements: { criteria: [{ category: "skill", value: "Python", provenance: "explicit", evidence: [{ text: "Python required" }] }] },
    eligibility: { reasons: [] },
    matching: { outcome: "match", score: 0.9, uncertainty: false, criteria: [] },
  }],
};

describe("App", () => {
  it("renders accessible search fields, a disabled button when unconfigured, and configuration guidance", () => {
    vi.stubEnv("VITE_API_BASE_URL", " ");
    const html = renderToStaticMarkup(<App />);
    expect(html).toContain('role="status"');
    expect(html).toContain("VITE_API_BASE_URL");
    expect(html).toContain('id="keywords"');
    expect(html).toContain('id="location"');
    expect(html).toContain('type="submit" disabled=""');
  });

  it("renders populated results, provenance, evidence, and safe original link", () => {
    const html = renderToStaticMarkup(<SearchResults response={response} />);
    expect(html).toContain("Engineer");
    expect(html).toContain("Example Co");
    expect(html).toContain("Example Board");
    expect(html).toContain("provenance: explicit");
    expect(html).toContain("Python required");
    expect(html).toContain('target="_blank" rel="noopener noreferrer"');
    expect(html).not.toContain("No results found");
  });

  it("renders empty, excluded, optional-field, and transient eligibility states distinctly", () => {
    expect(renderToStaticMarkup(<SearchResults response={{ ...response, results: [] }} />)).toContain("No results found");
    const excluded: SearchRunResponse = { ...response, results: [{ listing: { title: "Role", original_url: "javascript:alert(1)" }, status: "excluded", eligibility: { reasons: ["Location requirement conflicts"] } }] };
    const html = renderToStaticMarkup(<SearchResults response={excluded} />);
    expect(html).toContain("not assessed (eligibility exclusion)");
    expect(html).toContain("available for this run");
    expect(html).toContain("Original posting link unavailable.");
    expect(html).not.toContain("javascript:");
    expect(html).not.toContain("Semantic match: <strong>");
  });

  it("renders evidence as text rather than markup", () => {
    const unsafe = { ...response, results: [{ ...response.results[0], requirements: { criteria: [{ category: "skill", value: "x", provenance: "inferred" as const, evidence: [{ text: "<img src=x onerror=alert(1)>" }] }] } }] };
    const html = renderToStaticMarkup(<SearchResults response={unsafe} />);
    expect(html).toContain("&lt;img");
    expect(html).not.toContain("<img");
  });

  it("announces loading and shows partial results with a safe failure message", () => {
    const loading = renderToStaticMarkup(<SearchRunState loading notice="" error={null} response={null} />);
    expect(loading).toContain("Searching listings");
    expect(loading).toContain('aria-live="polite"');
    const failed: SearchRunResponse = { ...response, status: "failed", failure_reason: "workflow_failed" };
    const html = renderToStaticMarkup(<SearchRunState loading={false} notice="Search finished with a failure." error="The search could not be completed (workflow_failed). Partial results are shown below when available." response={failed} />);
    expect(html).toContain('role="alert"');
    expect(html).toContain("workflow_failed");
    expect(html).toContain("Engineer");
  });

  it("shows recoverable error and empty response states", () => {
    const html = renderToStaticMarkup(<SearchRunState loading={false} notice="Search failed." error="The search could not be completed. Check the API connection and try again." response={null} />);
    expect(html).toContain("Check the API connection and try again.");
    const empty = renderToStaticMarkup(<SearchRunState loading={false} notice="Search completed. 0 results found." error={null} response={{ ...response, results: [] }} />);
    expect(empty).toContain("No results found for this search.");
  });

  it("submits exactly once while pending, disables loading, and renders partial failure results", async () => {
    let resolveFetch!: (response: Response) => void;
    const fetchMock = vi.fn(() => new Promise<Response>((resolve) => { resolveFetch = resolve; }));
    vi.stubGlobal("fetch", fetchMock);
    const state: SearchSubmissionState = {
      apiBaseUrl: "http://localhost:8000/", keywords: "  platform engineer ", location: " Amsterdam ", inFlight: { current: false },
      setLoading: vi.fn(), setResponse: vi.fn(), setError: vi.fn(), setNotice: vi.fn(),
    };
    const event = { preventDefault: vi.fn() };
    const first = submitSearch(event, state);
    expect(state.inFlight.current).toBe(true);
    expect(state.setLoading).toHaveBeenLastCalledWith(true);
    await submitSearch(event, state);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith("http://localhost:8000/search-runs", expect.objectContaining({
      method: "POST", body: JSON.stringify({ query: { keywords: ["platform engineer"], region: "Amsterdam" } }),
    }));

    const failed: SearchRunResponse = { run_id: "r-failed", status: "failed", failure_reason: "workflow_failed", results: [{ listing: { title: "Partial listing" }, status: "uncertain" }] };
    resolveFetch(new Response(JSON.stringify(failed), { status: 502 }));
    await first;
    expect(state.inFlight.current).toBe(false);
    expect(state.setLoading).toHaveBeenLastCalledWith(false);
    expect(state.setResponse).toHaveBeenCalledWith(failed);
    expect(state.setError).toHaveBeenCalledWith(expect.stringContaining("workflow_failed"));
    const rendered = renderToStaticMarkup(<SearchRunState loading={false} notice="Search finished with a failure." error="The search could not be completed (workflow_failed). Partial results are shown below when available." response={failed} />);
    expect(rendered).toContain("Partial listing");
    expect(rendered).toContain('role="alert"');
  });

  it("prevents request creation when the API is unconfigured", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const state: SearchSubmissionState = {
      apiBaseUrl: "  ", keywords: "engineer", location: "", inFlight: { current: false },
      setLoading: vi.fn(), setResponse: vi.fn(), setError: vi.fn(), setNotice: vi.fn(),
    };
    await submitSearch({ preventDefault: vi.fn() }, state);
    expect(fetchMock).not.toHaveBeenCalled();
    expect(state.setLoading).not.toHaveBeenCalled();
  });

  it("exposes keyboard-operable review actions only on durable results", () => {
    const durable: SearchRunResponse = { ...response, results: [{ ...response.results[0], persisted_ref: "Synthetic:role-1", listing: { ...response.results[0].listing, source_listing_id: "role-1" }, review_status: "unreviewed" }] };
    const html = renderToStaticMarkup(<SearchResults response={durable} apiBaseUrl="http://localhost:8000" />);
    expect(html).toContain("Current status: unreviewed");
    expect(html).toContain(">Save</button>");
    expect(html).toContain(">Dismiss</button>");
    expect(html).toContain(">Manual review</button>");
    const transient = renderToStaticMarkup(<SearchResults response={{ ...response, results: [{ ...response.results[0], status: "uncertain", persisted_ref: null }] }} apiBaseUrl="http://localhost:8000" />);
    expect(transient).not.toContain("Manual review</button>");
    expect(transient).toContain("cannot be recovered after reload");
  });

  it("confirms each review action only after the API response and preserves status on failure", async () => {
    for (const action of ["saved", "dismissed", "manual_review"] as const satisfies readonly ReviewAction[]) {
      vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ source: "Synthetic", source_listing_id: "role-1", status: action }), { status: 200 })));
      const setStatus = vi.fn();
      const state: ReviewSubmissionState = { apiBaseUrl: "http://localhost:8000", source: "Synthetic", sourceListingId: "role-1", action, setPending: vi.fn(), setStatus, setError: vi.fn() };
      await submitReviewAction(state);
      expect(fetch).toHaveBeenCalledWith("http://localhost:8000/review-decisions", expect.objectContaining({ method: "PUT", body: JSON.stringify({ source: "Synthetic", source_listing_id: "role-1", status: action }) }));
      expect(setStatus).toHaveBeenCalledWith(action);
    }
    const retryFetch = vi.fn()
      .mockRejectedValueOnce(new Error("private server details"))
      .mockResolvedValueOnce(new Response(JSON.stringify({ source: "Synthetic", source_listing_id: "role-1", status: "saved" }), { status: 200 }));
    vi.stubGlobal("fetch", retryFetch);
    const setStatus = vi.fn();
    const setError = vi.fn();
    const failedState: ReviewSubmissionState = { apiBaseUrl: "http://localhost:8000", source: "Synthetic", sourceListingId: "role-1", action: "saved", setPending: vi.fn(), setStatus, setError };
    await submitReviewAction(failedState);
    expect(setStatus).not.toHaveBeenCalled();
    expect(setError).toHaveBeenCalledWith("Could not update review status. Please try again.");
    await submitReviewAction(failedState);
    expect(setStatus).toHaveBeenCalledWith("saved");
    expect(setError).toHaveBeenLastCalledWith(null);
  });

  it("disables every review action while that listing update is pending", () => {
    const html = renderToStaticMarkup(<ReviewActionButtons pending onAction={vi.fn()} />);
    expect((html.match(/disabled=""/g) ?? [])).toHaveLength(3);
  });

  it("filters semantic outcomes and normalized locations with intersection and clearable dimensions", () => {
    const results: SearchRunResponse["results"] = [
      { listing: { title: "A", location: "  Amsterdam   North " }, status: "suitable", matching: { outcome: "match" } },
      { listing: { title: "B", location: "Amsterdam North" }, status: "suitable", matching: { outcome: "no_match" } },
      { listing: { title: "C" }, status: "excluded" },
      { listing: { title: "D", location: "Rotterdam" }, status: "suitable", matching: { outcome: "partial_match" } },
    ];
    expect(filterSearchResults(results, "match", "amsterdam north").map((item) => item.listing?.title)).toEqual(["A"]);
    expect(filterSearchResults(results, "not_assessed", "location_unavailable").map((item) => item.listing?.title)).toEqual(["C"]);
    expect(filterSearchResults(results, "all", "amsterdam north")).toHaveLength(2);
    expect(filterSearchResults(results, "unknown", "all")).toHaveLength(0);
    expect(filterSearchResults(results, "all", "all")).toHaveLength(4);
  });

  it("renders filter controls, selects a combination to show filtered-empty, then clears to restore results", () => {
    const results: SearchRunResponse["results"] = [
      { listing: { title: "Match listing", location: "Amsterdam" }, status: "suitable", matching: { outcome: "match" } },
      { listing: { title: "Partial listing", location: "Rotterdam" }, status: "suitable", matching: { outcome: "partial_match" } },
    ];
    let outcome = "all";
    let location = "all";
    const makeControls = () => ResultFilterControls({
      outcome, location, locations: [["amsterdam", "Amsterdam"], ["rotterdam", "Rotterdam"]],
      onOutcomeChange: (value) => { outcome = value; },
      onLocationChange: (value) => { location = value; },
      onClear: () => { outcome = "all"; location = "all"; },
    });
    const initialTree = makeControls();
    const initialMarkup = renderToStaticMarkup(initialTree);
    expect(initialMarkup).toContain('aria-label="Result filters"');
    const controls = initialTree.props.children as ReactElement[];
    const selects = controls.filter((element) => element.type === "select") as ReactElement<{ onChange: (event: { target: { value: string } }) => void }>[];
    selects[0].props.onChange({ target: { value: "no_match" } });
    selects[1].props.onChange({ target: { value: "amsterdam" } });
    expect(filterSearchResults(results, outcome, location)).toEqual([]);
    const empty = renderToStaticMarkup(<FilteredResults total={results.length} visible={0}><ol /></FilteredResults>);
    expect(empty).toContain("No results match the selected filters.");
    const filteredControls = makeControls();
    expect(renderToStaticMarkup(filteredControls)).toContain("Clear filters");
    const filteredChildren = filteredControls.props.children as ReactElement[];
    const clearButton = filteredChildren.find((element) => element.type === "button") as ReactElement<{ onClick: () => void }>;
    clearButton.props.onClick();
    const restored = filterSearchResults(results, outcome, location);
    expect(restored).toHaveLength(2);
    expect(renderToStaticMarkup(<FilteredResults total={results.length} visible={restored.length}><ol><li>Match listing</li><li>Partial listing</li></ol></FilteredResults>)).toContain("Partial listing");
  });

  it("uses browser select and click events to show filtered-empty, then restore all results", async () => {
    const results: SearchRunResponse["results"] = [
      { listing: { title: "Match listing", location: "Amsterdam" }, status: "suitable", matching: { outcome: "match" } },
      { listing: { title: "Partial listing", location: "Rotterdam" }, status: "suitable", matching: { outcome: "partial_match" } },
    ];
    const container = document.createElement("div");
    document.body.appendChild(container);
    mountedContainer = container;
    mountedRoot = createRoot(container);
    await act(async () => mountedRoot?.render(<SearchResults response={{ run_id: "filter-run", status: "completed", results }} />));

    const outcome = container.querySelector<HTMLSelectElement>("#outcome-filter")!;
    const location = container.querySelector<HTMLSelectElement>("#location-filter")!;
    const setNativeValue = (element: HTMLSelectElement, value: string) => {
      Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value")?.set?.call(element, value);
      element.dispatchEvent(new Event("change", { bubbles: true }));
    };
    await act(async () => {
      setNativeValue(outcome, "no_match");
      setNativeValue(location, "amsterdam");
    });
    expect(container.textContent).toContain("No results match the selected filters.");
    expect(container.textContent).not.toContain("Match listing");
    expect(container.textContent).not.toContain("Partial listing");

    const clear = [...container.querySelectorAll("button")].find((button) => button.textContent === "Clear filters")!;
    await act(async () => clear.click());
    expect(container.textContent).not.toContain("No results match the selected filters.");
    expect(container.textContent).toContain("Match listing");
    expect(container.textContent).toContain("Partial listing");
  });

  it("restores the UUID-only session run with current review status and clears invalid identifiers", async () => {
    const runId = "123e4567-e89b-42d3-a456-426614174000";
    const values = new Map<string, string>([[LATEST_RUN_STORAGE_KEY, runId]]);
    const storage = { getItem: (key: string) => values.get(key) ?? null, setItem: (key: string, value: string) => values.set(key, value), removeItem: (key: string) => { values.delete(key); } };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({
      run_id: runId, status: "completed", eligibility_explanations_available: false,
      results: [{ listing: { source: "Synthetic", source_listing_id: "role-1", title: "Role" }, requirements: [], match_outcome: "match", score: 0.8, review_status: "saved" }],
    }), { status: 200 })));
    const restored = await restoreLatestSearch("http://localhost:8000", storage);
    expect(fetch).toHaveBeenCalledWith(`http://localhost:8000/search-runs/${runId}`, expect.objectContaining({ method: "GET" }));
    expect(restored?.results[0].review_status).toBe("saved");
    expect(restored?.results[0].persisted_ref).toBe("durable");
    values.set(LATEST_RUN_STORAGE_KEY, "not-a-public-uuid");
    expect(await restoreLatestSearch("http://localhost:8000", storage)).toBeNull();
    expect(values.has(LATEST_RUN_STORAGE_KEY)).toBe(false);
  });
});
