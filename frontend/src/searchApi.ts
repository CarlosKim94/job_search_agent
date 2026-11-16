export interface SearchRunResponse {
  run_id: string;
  status: "completed" | "failed" | string;
  results: SearchResult[];
  failure_reason?: string | null;
  eligibility_explanations_available?: boolean;
}

export interface SearchResult {
  listing?: Record<string, unknown>;
  status: "suitable" | "uncertain" | "excluded" | string;
  requirements?: { criteria?: Requirement[] };
  eligibility?: { outcome?: string; reasons?: string[] };
  matching?: {
    outcome?: string;
    score?: number | null;
    uncertainty?: boolean;
    criteria?: MatchCriterion[];
  } | null;
  persisted_ref?: string | null;
  review_status?: ReviewStatus;
}

export type ReviewStatus = "unreviewed" | "saved" | "dismissed" | "manual_review";
export type ReviewAction = Exclude<ReviewStatus, "unreviewed">;

export interface RetrievedSearchRun {
  run_id: string;
  status: string;
  results: {
    listing: Record<string, unknown>;
    requirements: { requirement_text: string; category: string | null; provenance: "explicit" | "inferred" | "unknown" }[];
    match_outcome: "match" | "partial_match" | "no_match" | "unknown";
    score: number | null;
    review_status: ReviewStatus;
  }[];
  eligibility_explanations_available: false;
}

interface Requirement {
  category?: string;
  value?: unknown;
  provenance?: "explicit" | "inferred" | "unknown";
  evidence?: { text?: string | null }[];
}

interface MatchCriterion {
  category?: string;
  status?: string;
  supporting_evidence?: { field: string; value: unknown }[];
  conflicting_evidence?: { field: string; value: unknown }[];
  missing_evidence?: string[];
  job_evidence?: { text?: string | null }[];
}

export async function postSearchRun(apiBaseUrl: string, query: { keywords: string[]; region: string }): Promise<SearchRunResponse> {
  const base = apiBaseUrl.replace(/\/+$/, "");
  let response: Response;
  try {
    response = await fetch(`${base}/search-runs`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query }),
    });
  } catch {
    throw new Error("search_request_failed");
  }
  let body: unknown;
  try {
    body = await response.json();
  } catch {
    throw new Error("search_response_invalid");
  }
  if (!body || typeof body !== "object") throw new Error("search_response_invalid");
  const payload = body as Partial<SearchRunResponse>;
  if (typeof payload.run_id !== "string" || !["completed", "failed"].includes(payload.status ?? "") || !Array.isArray(payload.results)) {
    throw new Error("search_response_invalid");
  }
  if (!response.ok && payload.status !== "failed") throw new Error("search_request_failed");
  return payload as SearchRunResponse;
}

export function isPublicRunId(value: string | null): value is string {
  return value !== null && /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(value);
}

export async function getSearchRun(apiBaseUrl: string, runId: string): Promise<RetrievedSearchRun> {
  return requestJson<RetrievedSearchRun>(`${apiBaseUrl.replace(/\/+$/, "")}/search-runs/${encodeURIComponent(runId)}`, { method: "GET" });
}

export async function putReviewDecision(apiBaseUrl: string, source: string, sourceListingId: string, status: ReviewAction): Promise<{ source: string; source_listing_id: string; status: ReviewStatus }> {
  return requestJson(`${apiBaseUrl.replace(/\/+$/, "")}/review-decisions`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ source, source_listing_id: sourceListingId, status }),
  });
}

async function requestJson<T>(url: string, init: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, init);
  } catch {
    throw new Error("request_failed");
  }
  let body: unknown;
  try {
    body = await response.json();
  } catch {
    throw new Error("response_invalid");
  }
  if (!response.ok || !body || typeof body !== "object") throw new Error("request_failed");
  return body as T;
}
