import { useState } from "react";

export function App() {
  const apiBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim();
  const [status, setStatus] = useState(
    apiBaseUrl
      ? "API endpoint configured. Job search will be connected in a later task."
      : "API endpoint not configured. Set VITE_API_BASE_URL in frontend/.env.local to use a local API. No request will be made while it is unset.",
  );

  function handleFindJobs() {
    setStatus(
      apiBaseUrl
        ? "Job search is not connected yet."
        : "API endpoint not configured. Set VITE_API_BASE_URL in frontend/.env.local; no request was sent.",
    );
  }

  return (
    <>
      <header>
        <nav aria-label="Primary navigation">
          <a href="#home">Personal AI Job Search Agent</a>
          <a href="#find-jobs">Find jobs</a>
        </nav>
      </header>
      <main id="home">
        <section aria-labelledby="page-title">
          <h1 id="page-title">Find your next opportunity</h1>
          <p>Search permitted job listings and review explainable recommendations.</p>
        </section>
        <section id="find-jobs" aria-labelledby="search-title">
          <h2 id="search-title">Start a job search</h2>
          <p role="status" aria-live="polite">{status}</p>
          <button type="button" onClick={handleFindJobs}>Find Jobs</button>
        </section>
      </main>
    </>
  );
}
