import json
import unittest
import urllib.error
from pathlib import Path

from backend.app.arbeitnow_client import (
    API_URL,
    ArbeitnowClient,
    ArbeitnowRateLimitError,
    ArbeitnowSourceError,
)


FIXTURE = Path(__file__).parent / "fixtures" / "arbeitnow_page.json"


class ArbeitnowClientTest(unittest.TestCase):
    def test_maps_listing_and_filters_region_and_keywords_locally(self):
        response = FIXTURE.read_bytes()
        requested = []

        def transport(url, timeout):
            requested.append((url, timeout))
            return response

        results = ArbeitnowClient(transport=transport).search(
            {"keywords": ["python"], "region": "Amsterdam"}
        )

        self.assertEqual(len(results), 1)
        listing = results[0]
        self.assertEqual(listing["source"], "Arbeitnow")
        self.assertEqual(listing["source_listing_id"], "senior-python-engineer-example-123")
        self.assertEqual(listing["original_url"], "https://www.arbeitnow.com/jobs/example/senior-python-engineer-example-123")
        self.assertEqual(listing["source_reference"], listing["original_url"])
        self.assertEqual(listing["title"], "Senior Python Engineer")
        self.assertEqual(listing["company_name"], "Example GmbH")
        self.assertEqual(listing["location"], "Amsterdam, Netherlands")
        self.assertEqual(listing["job_description"], "Build Python services for our Amsterdam team.")
        self.assertIsNotNone(listing["published_at"])
        self.assertNotIn("Amsterdam", requested[0][0])
        self.assertNotIn("python", requested[0][0].casefold())
        self.assertIn(f"{API_URL}?page=1", requested[0][0])

    def test_missing_optional_fields_are_unknown_and_do_not_crash(self):
        results = ArbeitnowClient(transport=lambda _url, _timeout: FIXTURE.read_bytes()).search(
            {"keywords": ["python"]}
        )
        german = next(item for item in results if item["source_listing_id"] == "german-python-engineer-456")
        self.assertIsNone(german["company_name"])
        self.assertIsNone(german["published_at"])
        self.assertEqual(german["job_description"], "")

    def test_pagination_is_sequential_bounded_and_sends_only_page(self):
        calls = []
        page1 = {"data": [], "links": {"next": "https://attacker.invalid/steal"}}
        page2 = {"data": [], "links": {"next": "https://www.arbeitnow.com/api/job-board-api?page=3"}}

        def transport(url, _timeout):
            calls.append(url)
            return json.dumps(page1 if len(calls) == 1 else page2).encode()

        ArbeitnowClient(transport=transport, max_pages=2).search({"keywords": ["python"]})
        self.assertEqual(calls, [f"{API_URL}?page=1", f"{API_URL}?page=2"])

    def test_rate_limit_has_distinct_safe_error(self):
        def transport(_url, _timeout):
            raise urllib.error.HTTPError(API_URL, 429, "too many", {}, None)

        with self.assertRaises(ArbeitnowRateLimitError) as caught:
            ArbeitnowClient(transport=transport).search({"keywords": ["python"]})
        self.assertEqual(caught.exception.reason, "source_rate_limited")

    def test_non_rate_limit_source_error_is_distinct_and_bounded(self):
        def transport(_url, _timeout):
            raise urllib.error.HTTPError(API_URL, 503, "secret response details", {}, None)

        with self.assertRaises(ArbeitnowSourceError) as caught:
            ArbeitnowClient(transport=transport).search({"keywords": ["python"]})
        self.assertEqual(caught.exception.reason, "source_http_error")
        self.assertNotIn("secret", str(caught.exception))

    def test_invalid_payload_is_a_safe_source_failure(self):
        with self.assertRaises(ArbeitnowSourceError) as caught:
            ArbeitnowClient(transport=lambda _url, _timeout: b"not json").search(
                {"keywords": ["python"]}
            )
        self.assertEqual(caught.exception.reason, "source_invalid_response")


if __name__ == "__main__":
    unittest.main()
