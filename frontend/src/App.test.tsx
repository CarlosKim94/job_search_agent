import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";

describe("App", () => {
  afterEach(() => vi.unstubAllEnvs());

  it("renders the page heading and keyboard-operable Find Jobs control", () => {
    const html = renderToStaticMarkup(<App />);

    expect(html).toContain('<h1 id="page-title">Find your next opportunity</h1>');
    expect(html).toContain('<nav aria-label="Primary navigation">');
    expect(html).toMatch(/<button type="button"[^>]*>Find Jobs<\/button>/);
  });

  it("explains the local behavior when the API endpoint is unset", () => {
    vi.stubEnv("VITE_API_BASE_URL", "");
    const html = renderToStaticMarkup(<App />);

    expect(html).toContain("VITE_API_BASE_URL");
    expect(html).toContain("No request will be made while it is unset.");
  });
});
