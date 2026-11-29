"""Contract tests for the local in-memory API implementation."""

import unittest

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.store import store


class InMemoryApiTest(unittest.TestCase):
    def setUp(self):
        store.profile = None
        store.runs.clear()
        store._results.clear()
        store.review_statuses.clear()
        self.client = TestClient(app)

    def test_health_and_profile_round_trip(self):
        self.assertEqual(self.client.get("/health").json(), {"status": "healthy"})
        self.assertEqual(self.client.get("/profile").status_code, 404)
        profile = {
            "skills": ["Python"],
            "experience_years": 2,
            "languages": [{"language": "Dutch", "proficiency": "B1"}],
            "preferred_locations": ["Netherlands"],
            "work_arrangement": "hybrid",
        }
        self.assertEqual(self.client.put("/profile", json=profile).json(), profile)
        self.assertEqual(self.client.get("/profile").json(), profile)

    def test_search_returns_labeled_local_demo_data_and_can_be_retrieved(self):
        response = self.client.post(
            "/search-runs",
            json={"query": {"keywords": ["Software Engineer"], "region": "Netherlands"}},
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["status"], "completed")
        self.assertEqual(len(payload["results"]), 1)
        item = payload["results"][0]
        self.assertTrue(item["listing"]["sample_data"])
        self.assertIsNone(item["listing"]["original_url"])
        self.assertEqual(item["status"], "uncertain")
        self.assertIsNone(item["matching"])
        self.assertIn("no real vacancy", item["eligibility"]["reasons"][0])
        self.assertEqual(self.client.get(f"/search-runs/{payload['run_id']}").status_code, 200)
        self.assertEqual(self.client.get("/search-runs/not-a-run").status_code, 404)

    def test_search_filters_by_region_and_validates_request(self):
        response = self.client.post(
            "/search-runs",
            json={"query": {"keywords": ["Engineer"], "region": "Berlin"}},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["results"]), 1)
        self.assertEqual(response.json()["results"][0]["listing"]["location"], "Berlin, Germany")
        self.assertEqual(
            self.client.post("/search-runs", json={"query": {"keywords": [], "region": ""}}).status_code,
            422,
        )

    def test_review_decisions_apply_only_to_seeded_listings(self):
        self.client.post(
            "/search-runs",
            json={"query": {"keywords": ["Engineer"], "region": ""}},
        )
        payload = {
            "source": "Synthetic demo data",
            "source_listing_id": "demo-software-engineer-nl",
            "status": "saved",
        }
        self.assertEqual(self.client.put("/review-decisions", json=payload).json()["status"], "saved")
        payload["source_listing_id"] = "missing"
        self.assertEqual(self.client.put("/review-decisions", json=payload).status_code, 404)


if __name__ == "__main__":
    unittest.main()
