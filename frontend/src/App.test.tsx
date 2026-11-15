import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { App } from "./App";

describe("App", () => {
  it("renders the initial scaffold page", () => {
    const html = renderToStaticMarkup(<App />);

    expect(html).toContain("Personal AI Job Search Agent");
    expect(html).toContain("Frontend scaffold is ready.");
  });
});
