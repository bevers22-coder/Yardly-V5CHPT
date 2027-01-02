import unittest
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.marketplace import LoginRateLimitedError

from app.main import (
    ProviderApplicationCreate,
    SearchCreate,
    app,
    cors_configuration,
    create_search,
    get_services,
)


class ApiTests(unittest.TestCase):
    def test_explicit_cors_origins_disable_development_wildcard(self):
        origins, origin_regex = cors_configuration(
            "https://yardly.example, https://admin.yardly.example"
        )
        self.assertEqual(
            origins,
            ["https://yardly.example", "https://admin.yardly.example"],
        )
        self.assertIsNone(origin_regex)

    def test_default_cors_allows_only_local_frontend_origins(self):
        origins, origin_regex = cors_configuration("")
        self.assertEqual(
            origins,
            ["http://localhost:5173", "http://127.0.0.1:5173"],
        )
        self.assertIsNone(origin_regex)

    def test_app_registers_cors_middleware(self):
        cors = next(
            middleware
            for middleware in app.user_middleware
            if middleware.cls is CORSMiddleware
        )
        self.assertTrue(cors.kwargs["allow_credentials"])

    def test_cors_preflight_allows_local_frontend_bearer_token_header(self):
        response = TestClient(app).options(
            "/api/provider/profile",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "PATCH",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers.get("access-control-allow-origin"),
            "http://localhost:5173",
        )
        allowed_headers = response.headers.get("access-control-allow-headers", "").lower()
        self.assertIn("authorization", allowed_headers)
        self.assertIn("content-type", allowed_headers)

    def test_provider_application_rejects_invalid_email_phone_and_zip(self):
        valid = {
            "business_name": "Green Lawn Co",
            "contact_name": "Alex Green",
            "email": "alex@example.com",
            "phone": "555-555-0100",
            "zip_code": "60540",
            "service_ids": ["lawn-care"],
        }
        for field, value in (("email", "not-an-email"), ("phone", "call me"), ("zip_code", "6054")):
            with self.subTest(field=field):
                with self.assertRaises(ValidationError):
                    ProviderApplicationCreate(**{**valid, field: value})

    def test_provider_application_requires_contact_details_and_a_service(self):
        with self.assertRaises(ValidationError):
            ProviderApplicationCreate(
                business_name="Green Lawn",
                contact_name="Alex Green",
                email="alex@example.com",
                phone="555-555-0100",
                zip_code="60540",
                service_ids=[],
            )

    def test_service_catalog_returns_available_services(self):
        with patch(
            "app.main.list_services",
            return_value=[{"id": "lawn-care", "name": "Lawn care"}],
        ):
            self.assertEqual(
                get_services(),
                {"services": [{"id": "lawn-care", "name": "Lawn care"}]},
            )

    def test_search_rejects_invalid_zip_codes(self):
        with self.assertRaises(ValidationError):
            SearchCreate(service_id="lawn-care", zip_code="1234")

    def test_search_rejects_malformed_service_ids(self):
        with self.assertRaises(ValidationError):
            SearchCreate(service_id="Lawn Care!", zip_code="60540")

    def test_search_rejects_unknown_services(self):
        with patch("app.main.list_services", return_value=[]):
            with self.assertRaises(HTTPException) as error:
                create_search(SearchCreate(service_id="not-a-service", zip_code="60540"))
        self.assertEqual(error.exception.status_code, 404)

    def test_valid_search_is_saved(self):
        with (
            patch(
                "app.main.list_services",
                return_value=[{"id": "lawn-care", "name": "Lawn care"}],
            ),
            patch("app.main.save_search") as save_search_mock,
        ):
            result = create_search(
                SearchCreate(service_id="lawn-care", zip_code="60540")
            )

        self.assertEqual(result["status"], "saved")
        self.assertEqual(result["service"], "Lawn care")
        self.assertEqual(result["zip_code"], "60540")
        save_search_mock.assert_called_once()

    def test_http_health_endpoint_reports_database_status(self):
        with patch(
            "app.main.check_database",
            return_value={"status": "connected", "engine": "sqlite"},
        ):
            response = TestClient(app).get("/api/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "healthy")
        self.assertEqual(response.json()["database"]["engine"], "sqlite")
        self.assertIn(response.json()["storage"]["mode"], {"persistent_mount", "ephemeral_or_unmanaged"})
        self.assertIn("warning", response.json()["storage"])

    def test_http_health_endpoint_returns_503_when_database_is_unavailable(self):
        with patch("app.main.check_database", side_effect=RuntimeError("offline")):
            response = TestClient(app).get("/api/health")

        self.assertEqual(response.status_code, 503)
        self.assertIn("database is not ready", response.json()["detail"])

    def test_http_service_catalog_returns_json(self):
        with patch(
            "app.main.list_services",
            return_value=[{"id": "lawn-care", "name": "Lawn care"}],
        ):
            response = TestClient(app).get("/api/services")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"services": [{"id": "lawn-care", "name": "Lawn care"}]},
        )

    def test_http_search_validates_and_saves_request(self):
        with (
            patch(
                "app.main.list_services",
                return_value=[{"id": "lawn-care", "name": "Lawn care"}],
            ),
            patch("app.main.save_search") as save_search_mock,
        ):
            response = TestClient(app).post(
                "/api/searches",
                json={"service_id": "lawn-care", "zip_code": "60540"},
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["status"], "saved")
        self.assertEqual(response.json()["zip_code"], "60540")
        self.assertIn("not available yet", response.json()["message"])
        save_search_mock.assert_called_once()

    def test_http_search_rejects_invalid_zip(self):
        response = TestClient(app).post(
            "/api/searches",
            json={"service_id": "lawn-care", "zip_code": "1234"},
        )

        self.assertEqual(response.status_code, 422)

    def test_http_provider_application_is_accepted_for_review(self):
        with patch("app.main.save_provider_application") as save_mock:
            response = TestClient(app).post(
                "/api/provider-applications",
                json={
                    "business_name": "Green Lawn Co",
                    "contact_name": "Alex Green",
                    "email": "ALEX@example.com",
                    "phone": "555-555-0100",
                    "description": "Lawn mowing and edging.",
                    "zip_code": "60540",
                    "service_ids": ["lawn-care"],
                    "contact_consent": True,
                },
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["status"], "pending_review")
        self.assertNotIn("email", response.json())
        self.assertEqual(save_mock.call_args.args[3], "alex@example.com")

    def test_http_provider_application_accepts_additional_service_areas(self):
        payload = {
            "business_name": "Green Lawn Co",
            "contact_name": "Alex Green",
            "email": "alex@example.com",
            "phone": "555-555-0100",
            "zip_code": "60540",
            "service_ids": ["lawn-care"],
            "service_area_zip_codes": ["60564", "60565"],
            "contact_consent": True,
        }
        with patch("app.main.save_provider_application") as save_mock:
            response = TestClient(app).post("/api/provider-applications", json=payload)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(save_mock.call_args.kwargs["service_area_zip_codes"], ["60564", "60565"])

    def test_http_provider_application_rejects_duplicate_or_invalid_service_area_zips(self):
        base = {
            "business_name": "Green Lawn Co",
            "contact_name": "Alex Green",
            "email": "alex@example.com",
            "phone": "555-555-0100",
            "zip_code": "60540",
            "service_ids": ["lawn-care"],
            "contact_consent": True,
        }
        for zips in (["60540"], ["60564", "60564"], ["6056A"]):
            with self.subTest(zips=zips):
                response = TestClient(app).post(
                    "/api/provider-applications",
                    json={**base, "service_area_zip_codes": zips},
                )
                self.assertEqual(response.status_code, 422)

    def test_http_provider_application_rejects_more_than_nine_additional_zips(self):
        payload = {
            "business_name": "Green Lawn Co",
            "contact_name": "Alex Green",
            "email": "alex@example.com",
            "phone": "555-555-0100",
            "zip_code": "60540",
            "service_ids": ["lawn-care"],
            "service_area_zip_codes": [f"605{i:02d}" for i in range(10)],
            "contact_consent": True,
        }
        response = TestClient(app).post("/api/provider-applications", json=payload)
        self.assertEqual(response.status_code, 422)

    def test_http_provider_application_requires_contact_consent(self):
        with patch("app.main.save_provider_application") as save_mock:
            response = TestClient(app).post(
                "/api/provider-applications",
                json={
                    "business_name": "Green Lawn Co",
                    "contact_name": "Alex Green",
                    "email": "alex@example.com",
                    "phone": "555-555-0100",
                    "zip_code": "60540",
                    "service_ids": ["lawn-care"],
                    "contact_consent": False,
                },
            )
        self.assertEqual(response.status_code, 422)
        save_mock.assert_not_called()

    def test_http_provider_application_rejects_duplicate_services(self):
        response = TestClient(app).post(
            "/api/provider-applications",
            json={
                "business_name": "Green Lawn Co",
                "contact_name": "Alex Green",
                "email": "alex@example.com",
                "phone": "555-555-0100",
                "zip_code": "60540",
                "service_ids": ["lawn-care", "lawn-care"],
            },
        )
        self.assertEqual(response.status_code, 422)

    def test_http_provider_search_returns_only_matching_directory_results(self):
        expected = [{
            "id": "provider-1",
            "business_name": "Green Lawn Co",
            "description": "Lawn mowing.",
            "primary_zip_code": "60540",
            "services": "Lawn care",
        }]
        with patch("app.main.list_providers", return_value=expected) as list_mock:
            response = TestClient(app).get(
                "/api/providers?service_id=lawn-care&zip_code=60540"
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"providers": expected})
        list_mock.assert_called_once_with("lawn-care", "60540")

    def test_http_professional_profile_read_requires_access_token(self):
        response = TestClient(app).get("/api/provider/profile")
        self.assertEqual(response.status_code, 401)

    def test_http_professional_profile_read_returns_authenticated_profile(self):
        expected = {"id": "provider-1", "business_name": "Green Lawn Co"}
        with patch("app.main.get_provider_id_for_access_token", return_value="provider-1"), patch(
            "app.main.get_public_provider_profile", return_value=expected
        ):
            response = TestClient(app).get(
                "/api/provider/profile",
                headers={"Authorization": "Bearer private-token"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"provider": expected})

    def test_http_professional_profile_update_requires_access_token(self):
        payload = {
            "business_name": "Green Lawn Co",
            "description": "Updated introduction",
            "primary_zip_code": "60540",
            "additional_zip_codes": ["60564"],
            "service_ids": ["lawn-care"],
            "availability_note": "Weekdays",
            "accepting_new_work": True,
        }
        response = TestClient(app).patch("/api/provider/profile", json=payload)
        self.assertEqual(response.status_code, 401)

    def test_http_professional_profile_update_uses_authenticated_provider(self):
        payload = {
            "business_name": "Green Lawn Co",
            "description": "Updated introduction",
            "primary_zip_code": "60540",
            "additional_zip_codes": ["60564"],
            "service_ids": ["lawn-care"],
            "availability_note": "Weekdays",
            "accepting_new_work": False,
        }
        with patch("app.main.get_provider_id_for_access_token", return_value="provider-1"), patch(
            "app.main.update_provider_profile", return_value=True
        ) as update_mock:
            response = TestClient(app).patch(
                "/api/provider/profile",
                json=payload,
                headers={"Authorization": "Bearer private-token"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(update_mock.call_args.args[0], "provider-1")
        self.assertFalse(update_mock.call_args.args[7])

    def test_http_professional_profile_update_rejects_revoked_token(self):
        payload = {
            "business_name": "Green Lawn Co",
            "primary_zip_code": "60540",
            "service_ids": ["lawn-care"],
        }
        with patch("app.main.get_provider_id_for_access_token", return_value=None):
            response = TestClient(app).patch(
                "/api/provider/profile", json=payload,
                headers={"Authorization": "Bearer revoked-token"},
            )
        self.assertEqual(response.status_code, 401)

    def test_http_provider_profile_returns_public_profile(self):
        expected = {
            "id": "provider-1",
            "business_name": "Green Lawn Co",
            "description": "Lawn mowing.",
            "primary_zip_code": "60540",
            "services": ["Lawn care"],
            "service_area_zip_codes": ["60540", "60564"],
        }
        with patch("app.main.get_public_provider_profile", return_value=expected):
            response = TestClient(app).get("/api/providers/provider-1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"provider": expected})
        self.assertNotIn("email", response.json()["provider"])
        self.assertNotIn("phone", response.json()["provider"])
        self.assertNotIn("contact_name", response.json()["provider"])

    def test_http_provider_profile_hides_missing_or_unapproved_profiles(self):
        with patch("app.main.get_public_provider_profile", return_value=None):
            response = TestClient(app).get("/api/providers/provider-pending")
        self.assertEqual(response.status_code, 404)

    def test_http_provider_search_requires_service_and_zip(self):
        response = TestClient(app).get("/api/providers?service_id=lawn-care&zip_code=1234")
        self.assertEqual(response.status_code, 422)


    def test_public_job_browse_accepts_valid_zip_code(self):
        with patch("app.main.list_public_jobs", return_value=[]) as browse_mock:
            response = TestClient(app).get("/api/jobs?zip_code=60540")
        self.assertEqual(response.status_code, 200)
        browse_mock.assert_called_once_with("60540", None)

    def test_public_job_browse_rejects_invalid_zip_code(self):
        response = TestClient(app).get("/api/jobs?zip_code=6054")
        self.assertEqual(response.status_code, 422)



    def test_teen_application_history_requires_active_teen_account(self):
        with patch("app.main.authenticated_account", return_value=(
            {"id": "teen-1", "role": "teen", "status": "active"}, "token"
        )), patch("app.main.list_my_applications", return_value=[]) as list_mock:
            response = TestClient(app).get(
                "/api/account/applications",
                headers={"Authorization": "Bearer test-token"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"applications": []})
        list_mock.assert_called_once_with("teen-1")

    def test_household_application_review_is_scoped_to_owned_job(self):
        with patch("app.main.authenticated_account", return_value=(
            {"id": "house-1", "role": "household", "status": "active"}, "token"
        )), patch("app.main.list_job_applications", return_value=None):
            response = TestClient(app).get(
                "/api/account/jobs/not-owned/applications",
                headers={"Authorization": "Bearer test-token"},
            )
        self.assertEqual(response.status_code, 404)

    def test_household_can_decide_a_pending_application(self):
        with patch("app.main.authenticated_account", return_value=(
            {"id": "house-1", "role": "household", "status": "active"}, "token"
        )), patch("app.main.decide_job_application", return_value=True) as decide_mock:
            response = TestClient(app).patch(
                "/api/account/applications/app-1",
                json={"decision": "accepted"},
                headers={"Authorization": "Bearer test-token"},
            )
        self.assertEqual(response.status_code, 200)
        decide_mock.assert_called_once_with("app-1", "house-1", "accepted")

    def test_application_decision_rejects_invalid_status(self):
        response = TestClient(app).patch(
            "/api/account/applications/app-1",
            json={"decision": "maybe"},
            headers={"Authorization": "Bearer test-token"},
        )
        self.assertEqual(response.status_code, 422)

    def test_http_search_returns_404_for_unknown_service(self):
        with patch("app.main.list_services", return_value=[]):
            response = TestClient(app).post(
                "/api/searches",
                json={"service_id": "not-a-service", "zip_code": "60540"},
            )

        self.assertEqual(response.status_code, 404)


    def test_household_cannot_read_teen_application_history(self):
        with patch("app.main.authenticated_account", return_value=(
            {"id": "house-1", "role": "household", "status": "active"}, "token"
        )), patch("app.main.list_my_applications") as list_mock:
            response = TestClient(app).get(
                "/api/account/applications",
                headers={"Authorization": "Bearer household-token"},
            )
        self.assertEqual(response.status_code, 403)
        list_mock.assert_not_called()

    def test_teen_cannot_read_household_job_dashboard(self):
        with patch("app.main.authenticated_account", return_value=(
            {"id": "teen-1", "role": "teen", "status": "active"}, "token"
        )), patch("app.main.list_my_jobs") as list_mock:
            response = TestClient(app).get(
                "/api/account/jobs",
                headers={"Authorization": "Bearer teen-token"},
            )
        self.assertEqual(response.status_code, 403)
        list_mock.assert_not_called()

    def test_teen_registration_rejects_missing_or_self_guardian_email(self):
        base = {
            "display_name": "Taylor Teen",
            "email": "taylor@example.com",
            "password": "a-long-test-password",
            "role": "teen",
        }
        missing = TestClient(app).post("/api/accounts", json=base)
        same = TestClient(app).post(
            "/api/accounts", json={**base, "guardian_email": "TAYLOR@example.com"}
        )
        self.assertEqual(missing.status_code, 422)
        self.assertEqual(same.status_code, 422)


    def test_http_login_returns_retry_after_when_rate_limited(self):
        with patch(
            "app.main.authenticate_account",
            side_effect=LoginRateLimitedError(90),
        ):
            response = TestClient(app).post(
                "/api/sessions",
                json={"email": "home@example.com", "password": "correct-horse-battery"},
            )
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.headers.get("retry-after"), "90")
        self.assertIn("Too many unsuccessful", response.json()["detail"])

    def test_http_sign_out_everywhere_revokes_all_account_sessions(self):
        account = {"id": "house-1", "role": "household", "status": "active"}
        with patch("app.main.authenticated_account", return_value=(account, "current-token")), patch(
            "app.main.revoke_all_sessions", return_value=3
        ) as revoke_mock:
            response = TestClient(app).delete(
                "/api/sessions",
                headers={"Authorization": "Bearer current-token"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "status": "signed_out_everywhere",
            "revoked_sessions": 3,
        })
        revoke_mock.assert_called_once_with("house-1")

    def test_http_password_change_returns_rotated_session(self):
        account = {"id": "house-1", "role": "household", "status": "active"}
        replacement = (account, "new-rotated-token")
        with patch("app.main.authenticated_account", return_value=(account, "old-token")), patch(
            "app.main.change_account_password", return_value=replacement
        ) as change_mock:
            response = TestClient(app).patch(
                "/api/accounts/me/password",
                json={
                    "current_password": "old-password",
                    "new_password": "a-new-secure-password",
                },
                headers={"Authorization": "Bearer old-token"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["access_token"], "new-rotated-token")
        self.assertEqual(response.json()["message"], "Password updated. Other sessions have been signed out.")
        change_mock.assert_called_once_with(
            "house-1", "old-password", "a-new-secure-password"
        )

    def test_http_password_change_rejects_incorrect_current_password(self):
        account = {"id": "house-1", "role": "household", "status": "active"}
        with patch("app.main.authenticated_account", return_value=(account, "old-token")), patch(
            "app.main.change_account_password", return_value=None
        ):
            response = TestClient(app).patch(
                "/api/accounts/me/password",
                json={
                    "current_password": "wrong-password",
                    "new_password": "a-new-secure-password",
                },
                headers={"Authorization": "Bearer old-token"},
            )
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
