import unittest
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.database import Database
from backend.app.profile_models import Profile
from backend.app.store import SQLAlchemyStore, get_store

PROFILE = {"skills": ["Python", "SQL"], "experience_years": 0, "languages": [{"language": "Dutch", "proficiency": "B1"}], "preferred_locations": [], "work_arrangement": "any"}


class ProfileEndpointTest(unittest.TestCase):
    def setUp(self):
        self.tempdir = TemporaryDirectory()
        database = Database(f"sqlite:///{Path(self.tempdir.name) / 'profile.db'}")
        self.store = SQLAlchemyStore(database)
        self.store.initialize()
        app.dependency_overrides[get_store] = lambda: self.store
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.store.database.dispose()
        self.tempdir.cleanup()

    def test_profile_round_trip_and_validation(self):
        self.assertEqual(self.client.get("/profile").status_code, 404)
        self.assertEqual(self.client.put("/profile", json=PROFILE).json(), PROFILE)
        self.assertEqual(self.client.get("/profile").json(), PROFILE)
        self.assertEqual(self.client.put("/profile", json={**PROFILE, "experience_years": -1}).status_code, 422)
        self.assertEqual(self.client.put("/profile", json={**PROFILE, "unexpected": True}).status_code, 422)

    def test_numeric_validation_accepts_decimal_and_rejects_invalid_values(self):
        self.assertEqual(Profile.model_validate({**PROFILE, "experience_years": Decimal("1.25")}).experience_years, 1.25)
        for value in (Decimal("NaN"), Decimal("Infinity"), Decimal("-1"), True, "1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                Profile.model_validate({**PROFILE, "experience_years": value})


if __name__ == "__main__":
    unittest.main()
