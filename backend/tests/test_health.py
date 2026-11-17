import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from backend.app.health import HealthService
from backend.app.main import app, get_health_service


class HealthyHealthService:
    def is_healthy(self) -> bool:
        return True


class UnhealthyHealthService:
    def is_healthy(self) -> bool:
        return False


class HealthEndpointTest(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        app.dependency_overrides[get_health_service] = HealthyHealthService

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        get_health_service.cache_clear()

    def test_health_returns_healthy_response_when_readiness_check_passes(self) -> None:
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "healthy"})

    def test_health_returns_service_unavailable_when_component_is_unhealthy(self) -> None:
        app.dependency_overrides[get_health_service] = UnhealthyHealthService

        response = self.client.get("/health")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"detail": "Service unavailable"})

    def test_readiness_fails_closed_without_database_configuration(self) -> None:
        with patch.dict(os.environ, {"POSTGRES_PASSWORD": ""}):
            service = HealthService.from_environment()

        self.assertFalse(service.is_healthy())

    def test_readiness_loads_expected_revision_from_alembic_config(self) -> None:
        with patch.dict(os.environ, {"POSTGRES_PASSWORD": "local-test-only"}):
            service = HealthService.from_environment()
        try:
            self.assertIsNotNone(service.engine)
            self.assertIsNotNone(service.expected_revision)
        finally:
            if service.engine is not None:
                service.engine.dispose()

    def test_readiness_requires_current_alembic_revision(self) -> None:
        engine = create_engine("sqlite://")
        with engine.begin() as connection:
            connection.execute(
                text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
            )
            connection.execute(text("INSERT INTO alembic_version VALUES ('head-1')"))

        self.assertTrue(HealthService(engine, "head-1").is_healthy())
        self.assertFalse(HealthService(engine, "head-2").is_healthy())
        self.assertEqual(HealthService(engine, "head-1").check_status(), (True, None))
        self.assertEqual(
            HealthService(engine, "head-2").check_status(),
            (False, "migration_not_current"),
        )
        engine.dispose()

    def test_configured_frontend_origin_can_preflight_api_calls(self) -> None:
        response = self.client.options(
            "/profile",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "PUT",
                "Access-Control-Request-Headers": "content-type",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers.get("access-control-allow-origin"), "http://localhost:5173"
        )
