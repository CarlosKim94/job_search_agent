import os
import unittest
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from backend.app.main import app, get_profile_store
from backend.app.profile_models import Profile


PROFILE = {
    "skills": ["Python", "SQL"],
    "experience_years": 0,
    "languages": [{"language": "Dutch", "proficiency": "B1"}],
    "preferred_locations": [],
    "work_arrangement": "any",
}


class MemoryProfileStore:
    def __init__(self):
        self.profile = None

    def get(self):
        return self.profile

    def put(self, profile):
        self.profile = profile
        return profile


class ProfileEndpointTest(unittest.TestCase):
    def setUp(self):
        self.store = MemoryProfileStore()
        app.dependency_overrides[get_profile_store] = lambda: self.store
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()

    def test_get_before_save_is_404(self):
        response = self.client.get("/profile")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {"detail": "Profile has not been saved"})

    def test_put_and_get_returns_only_documented_fields(self):
        response = self.client.put("/profile", json=PROFILE)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), PROFILE)
        self.assertEqual(self.client.get("/profile").json(), PROFILE)

    def test_numeric_validation_accepts_decimal_and_rejects_nonfinite_values(self):
        self.assertEqual(Profile.model_validate({**PROFILE, "experience_years": Decimal("1.25")}).experience_years, 1.25)
        for value in (Decimal("NaN"), Decimal("Infinity"), Decimal("-1"), True, "1"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    Profile.model_validate({**PROFILE, "experience_years": value})

    def test_invalid_update_does_not_mutate_profile(self):
        self.client.put("/profile", json=PROFILE)
        invalid_bodies = [
            {**PROFILE, "experience_years": -1},
            {**PROFILE, "experience_years": "2"},
            {**PROFILE, "skills": [""]},
            {**PROFILE, "preferred_locations": ["  "]},
            {**PROFILE, "languages": [{"language": "", "proficiency": "B1"}]},
            {**PROFILE, "languages": [{"language": "Dutch", "proficiency": "D1"}]},
            {**PROFILE, "work_arrangement": "office"},
            {**PROFILE, "unexpected": "value"},
        ]
        for body in invalid_bodies:
            with self.subTest(body=body):
                self.assertEqual(self.client.put("/profile", json=body).status_code, 422)
                self.assertEqual(self.client.get("/profile").json(), PROFILE)


@unittest.skipUnless(os.environ.get("RUN_PROFILE_DB_TESTS") == "1", "set RUN_PROFILE_DB_TESTS=1 for disposable PostgreSQL integration tests")
class ProfilePostgresIntegrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        database = os.environ.get("POSTGRES_DB", "")
        if not database.endswith("_test"):
            raise RuntimeError("Profile integration tests require POSTGRES_DB to end in _test")
        from alembic import command
        from alembic.config import Config
        from sqlalchemy import create_engine, text
        from sqlalchemy.engine import URL

        cls.engine = create_engine(URL.create(
            "postgresql+psycopg",
            username=os.environ.get("POSTGRES_USER", "job_search_agent"),
            password=os.environ.get("POSTGRES_PASSWORD", ""),
            host=os.environ.get("POSTGRES_HOST", "127.0.0.1"),
            port=int(os.environ.get("POSTGRES_PORT", "5432")),
            database=database,
        ))
        config = Config("backend/alembic.ini")
        command.upgrade(config, "head")
        with cls.engine.begin() as connection:
            connection.execute(text("DELETE FROM candidate_profile"))

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "engine"):
            from sqlalchemy import text
            with cls.engine.begin() as connection:
                connection.execute(text("DELETE FROM candidate_profile"))
            cls.engine.dispose()

    def setUp(self):
        app.dependency_overrides[get_profile_store] = lambda: __import__("backend.app.profile_store", fromlist=["PostgresProfileStore"]).PostgresProfileStore(self.engine)
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()

    def test_persistence_update_rejection_and_singleton(self):
        self.assertEqual(self.client.get("/profile").status_code, 404)
        self.assertEqual(self.client.put("/profile", json=PROFILE).json(), PROFILE)
        self.assertEqual(self.client.get("/profile").json(), PROFILE)
        changed = {**PROFILE, "experience_years": 4, "skills": ["Python"]}
        self.assertEqual(self.client.put("/profile", json=changed).json(), changed)
        self.assertEqual(self.client.get("/profile").json(), changed)
        self.assertEqual(self.client.put("/profile", json={**changed, "experience_years": -1}).status_code, 422)
        with self.engine.connect() as connection:
            self.assertEqual(connection.execute(text("SELECT count(*) FROM candidate_profile")).scalar_one(), 1)
            try:
                connection.execute(text("INSERT INTO candidate_profile (id, skills, experience_years, languages, preferred_locations, work_arrangement) VALUES (2, '[]', 0, '[]', '[]', 'any')"))
            except IntegrityError:
                connection.rollback()
            else:
                connection.rollback()
                self.fail("database accepted a second profile id")
