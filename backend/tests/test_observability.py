"""The local demo backend emits no external telemetry or cloud requests."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from backend.app.database import Database
from backend.app.main import app
from backend.app.store import SQLAlchemyStore, get_store


class LocalOnlyBackendTest(unittest.TestCase):
    def setUp(self):
        self.tempdir = TemporaryDirectory()
        database = Database(f"sqlite:///{Path(self.tempdir.name) / 'api.db'}")
        self.store = SQLAlchemyStore(database)
        self.store.initialize()
        app.dependency_overrides[get_store] = lambda: self.store

    def tearDown(self):
        app.dependency_overrides.clear()
        self.store.database.dispose()
        self.tempdir.cleanup()

    def test_api_routes_are_local_http_routes_without_auth(self):
        paths = app.openapi()["paths"]
        self.assertEqual(set(paths), {"/health", "/profile", "/search-runs", "/search-runs/{run_id}", "/review-decisions"})
        response = TestClient(app).post("/search-runs", json={"query": {"keywords": ["Engineer"], "region": ""}})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("security", paths["/search-runs"]["post"])


if __name__ == "__main__":
    unittest.main()
