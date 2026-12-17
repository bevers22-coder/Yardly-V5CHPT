import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


class ApiHttpTests(unittest.TestCase):
    """Exercise the real ASGI routes, request validation, and HTTP responses."""

    def setUp(self):
        self.client = TestClient(app)

    def test_health_route_reports_database_status(self):
        with patch(
            "app.main.check_database",
            return_value={"status": "connected", "engine": "sqlite"},
        ):
            response = self.client.get("/api/health")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["status"], "healthy")
        self.assertEqual(payload["database"]["engine"], "sqlite")
        self.assertIn("frontend", payload)

    def test_health_route_returns_503_when_database_is_unavailable(self):
        with patch("app.main.check_database", side_effect=RuntimeError("database down")):
            response = self.client.get("/api/health")

        self.assertEqual(response.status_code, 503)
        self.assertIn("database is not ready", response.json()["detail"])

    def test_services_route_returns_catalogue(self):
        services = [{"id": "lawn-care", "name": "Lawn care"}]
        with patch("app.main.list_services", return_value=services):
            response = self.client.get("/api/services")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"services": services})

    def test_search_route_saves_valid_request(self):
        services = [{"id": "lawn-care", "name": "Lawn care"}]
        with (
            patch("app.main.list_services", return_value=services),
            patch("app.main.save_search") as save_search,
        ):
            response = self.client.post(
                "/api/searches",
                json={"service_id": "lawn-care", "zip_code": "60540"},
            )

        self.assertEqual(response.status_code, 201)
        payload = response.json()
        self.assertEqual(payload["status"], "saved")
        self.assertEqual(payload["zip_code"], "60540")
        self.assertEqual(payload["service"], "Lawn care")
        self.assertEqual(len(payload["id"]), 36)
        save_search.assert_called_once()
        self.assertIn("no professionals have been contacted", payload["message"])

    def test_search_route_saves_optional_project_details_and_timeframe(self):
        services = [{"id": "lawn-care", "name": "Lawn care"}]
        with (
            patch("app.main.list_services", return_value=services),
            patch("app.main.save_search") as save_search,
        ):
            response = self.client.post(
                "/api/searches",
                json={
                    "service_id": "lawn-care",
                    "zip_code": "60540",
                    "project_details": "Mow and edge front and back lawn.",
                    "timeframe": "next-week",
                },
            )

        self.assertEqual(response.status_code, 201)
        payload = response.json()
        self.assertEqual(payload["project_details"], "Mow and edge front and back lawn.")
        self.assertEqual(payload["timeframe"], "next-week")
        save_search.assert_called_once()
        self.assertEqual(save_search.call_args.kwargs["project_details"], "Mow and edge front and back lawn.")
        self.assertEqual(save_search.call_args.kwargs["timeframe"], "next-week")

    def test_search_route_rejects_unknown_timeframe(self):
        response = self.client.post(
            "/api/searches",
            json={"service_id": "lawn-care", "zip_code": "60540", "timeframe": "tomorrow"},
        )
        self.assertEqual(response.status_code, 422)

    def test_professional_registration_and_exact_zip_search(self):
        services = [{"id": "lawn-care", "name": "Lawn care"}]
        payload = {
            "contact_name": "Jordan Smith", "business_name": "Green Edge Lawn Co.",
            "email": "jordan@example.com", "service_id": "lawn-care",
            "zip_code": "60540", "description": "Weekly mowing and edging.",
        }
        with patch("app.main.list_services", return_value=services), patch("app.main.create_professional") as create_profile:
            response = self.client.post("/api/professionals", json=payload)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["status"], "published_preview")
        self.assertEqual(create_profile.call_args.args[1:7], (
            "Jordan Smith", "Green Edge Lawn Co.", "jordan@example.com",
            "lawn-care", "60540", "Weekly mowing and edging.",
        ))

    def test_professional_registration_rejects_invalid_email(self):
        response = self.client.post("/api/professionals", json={
            "contact_name": "Jordan Smith", "business_name": "Green Edge Lawn Co.",
            "email": "not-an-email", "service_id": "lawn-care", "zip_code": "60540",
        })
        self.assertEqual(response.status_code, 422)

    def test_professional_search_returns_exact_zip_service_matches(self):
        profiles = [{"id": "p1", "business_name": "Green Edge Lawn Co.", "zip_code": "60540"}]
        with patch("app.main.list_services", return_value=[{"id": "lawn-care", "name": "Lawn care"}]), patch("app.main.find_professionals", return_value=profiles) as find_profiles:
            response = self.client.get("/api/professionals?zip_code=60540&service_id=lawn-care")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["professionals"], profiles)
        self.assertFalse(response.json()["verified"])
        find_profiles.assert_called_once_with("lawn-care", "60540")

    def test_search_route_rejects_invalid_zip(self):
        response = self.client.post(
            "/api/searches",
            json={"service_id": "lawn-care", "zip_code": "6054"},
        )
        self.assertEqual(response.status_code, 422)

    def test_search_route_rejects_unknown_service(self):
        with patch("app.main.list_services", return_value=[]):
            response = self.client.post(
                "/api/searches",
                json={"service_id": "unknown-service", "zip_code": "60540"},
            )

        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
