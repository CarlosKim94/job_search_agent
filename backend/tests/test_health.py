import unittest

from fastapi.testclient import TestClient

from backend.app.main import app


class HealthEndpointTest(unittest.TestCase):
    def test_health_is_local_and_ready_without_database_configuration(self):
        response = TestClient(app).get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "healthy"})

    def test_configured_frontend_origin_can_preflight_api_calls(self):
        response = TestClient(app).options(
            "/profile",
            headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "PUT", "Access-Control-Request-Headers": "content-type"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("access-control-allow-origin"), "http://localhost:5173")


if __name__ == "__main__":
    unittest.main()
