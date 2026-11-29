import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.database import Database
from backend.app.store import SQLAlchemyStore, get_store


class SearchRunsApiTest(unittest.TestCase):
    def setUp(self):
        self.tempdir = TemporaryDirectory()
        database = Database(f"sqlite:///{Path(self.tempdir.name) / 'search.db'}")
        self.store = SQLAlchemyStore(database)
        self.store.initialize()
        app.dependency_overrides[get_store] = lambda: self.store
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.store.database.dispose()
        self.tempdir.cleanup()

    def test_search_run_returns_seeded_sample_results(self):
        response = self.client.post("/search-runs", json={"query": {"keywords": ["Engineer"], "region": "Netherlands"}})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "completed")
        self.assertEqual(len(body["results"]), 1)
        self.assertTrue(body["results"][0]["listing"]["sample_data"])
        self.assertIsNone(body["results"][0]["listing"]["original_url"])
        self.assertEqual(body["results"][0]["status"], "uncertain")
        self.assertEqual(self.client.get(f"/search-runs/{body['run_id']}").status_code, 200)
        retrieved = self.client.get(f"/search-runs/{body['run_id']}").json()
        self.assertEqual(retrieved["results"][0]["match_outcome"], "unknown")
        self.assertFalse(retrieved["eligibility_explanations_available"])

    def test_query_validation_region_filter_and_review_actions(self):
        self.assertEqual(self.client.post("/search-runs", json={"query": {"keywords": [], "region": ""}}).status_code, 422)
        response = self.client.post("/search-runs", json={"query": {"keywords": ["Engineer"], "region": "Berlin"}})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["results"][0]["listing"]["location"], "Berlin, Germany")
        decision = {"source": "Synthetic demo data", "source_listing_id": "demo-data-engineer-de", "status": "saved"}
        self.assertEqual(self.client.put("/review-decisions", json=decision).json()["status"], "saved")
        run_id = response.json()["run_id"]
        self.assertEqual(self.client.get(f"/search-runs/{run_id}").json()["results"][0]["review_status"], "saved")
        decision["source_listing_id"] = "unknown"
        self.assertEqual(self.client.put("/review-decisions", json=decision).status_code, 404)

    def test_search_body_is_limited_to_64_kib(self):
        response = self.client.post(
            "/search-runs",
            json={"query": {"keywords": ["x" * (64 * 1024)], "region": ""}},
        )
        self.assertEqual(response.status_code, 413)


if __name__ == "__main__":
    unittest.main()
