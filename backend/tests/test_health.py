import unittest

from fastapi.testclient import TestClient

from backend.app.main import app, get_health_service


class UnhealthyHealthService:
    def is_healthy(self) -> bool:
        return False


class HealthEndpointTest(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_health_returns_healthy_response(self) -> None:
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "healthy"})

    def test_health_returns_service_unavailable_when_component_is_unhealthy(self) -> None:
        app.dependency_overrides[get_health_service] = UnhealthyHealthService

        response = self.client.get("/health")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"detail": "Service unavailable"})
