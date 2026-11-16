export interface SearchRunResponse {
  run_id: string;
  status: "completed" | "failed" | string;
  results: SearchResult[];
  failure_reason?: string | null;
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
