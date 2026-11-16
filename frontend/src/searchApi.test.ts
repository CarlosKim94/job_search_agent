import { afterEach, describe, expect, it, vi } from "vitest";
import { postSearchRun } from "./searchApi";

afterEach(() => vi.unstubAllGlobals());

describe("postSearchRun", () => {
  it("posts only the confirmed keyword and region query and accepts completed JSON", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ run_id: "r1", status: "completed", results: [] }), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    await expect(postSearchRun("http://localhost:8000/", { keywords: ["engineer"], region: "Amsterdam" })).resolves.toMatchObject({ status: "completed", results: [] });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith("http://localhost:8000/search-runs", expect.objectContaining({ method: "POST", body: JSON.stringify({ query: { keywords: ["engineer"], region: "Amsterdam" } }) }));
  });

  it("preserves failed responses with partial results, without exposing transport details", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ run_id: "r1", status: "failed", failure_reason: "workflow_failed", results: [{ status: "uncertain" }] }), { status: 502 })));
    await expect(postSearchRun("http://localhost:8000", { keywords: ["engineer"], region: "" })).resolves.toMatchObject({ status: "failed", failure_reason: "workflow_failed", results: [{ status: "uncertain" }] });
  });

  it("rejects network errors and invalid/non-success responses with stable errors", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("secret raw transport detail")));
    await expect(postSearchRun("http://localhost:8000", { keywords: ["x"], region: "" })).rejects.toThrow("search_request_failed");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("not json", { status: 500 })));
    await expect(postSearchRun("http://localhost:8000", { keywords: ["x"], region: "" })).rejects.toThrow("search_response_invalid");
  });
});
