import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App, SearchResults, SearchRunState, submitSearch, type SearchSubmissionState } from "./App";
import type { SearchRunResponse } from "./searchApi";

afterEach(() => vi.unstubAllEnvs());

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
    expect(html).not.toContain("no_match");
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
});
