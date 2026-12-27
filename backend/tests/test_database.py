import sqlite3
import tempfile
import unittest
from pathlib import Path

from app.database import (
    check_database,
    initialize_database,
    get_public_provider_profile,
    get_provider_id_for_access_token,
    issue_provider_access_token,
    revoke_provider_access_tokens,
    update_provider_profile,
    list_pending_provider_applications,
    list_providers,
    list_services,
    review_provider_application,
    save_provider_application,
    save_search,
)


class DatabaseTests(unittest.TestCase):
    def test_service_catalog_is_seeded(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "yardly-test.sqlite3"
            services = list_services(database_path)
            self.assertEqual(
                {service["id"] for service in services},
                {"lawn-care", "landscaping", "yard-cleanup", "snow-removal"},
            )

    def test_database_health_check_confirms_connection(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "yardly-test.sqlite3"
            list_services(database_path)
            self.assertEqual(
                check_database(database_path),
                {"status": "connected", "engine": "sqlite"},
            )

    def test_inactive_services_are_not_returned(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "yardly-test.sqlite3"
            list_services(database_path)
            with sqlite3.connect(database_path) as connection:
                connection.execute(
                    "UPDATE services SET is_active = 0 WHERE id = ?",
                    ("snow-removal",),
                )

            services = list_services(database_path)
            self.assertNotIn("snow-removal", {service["id"] for service in services})

    def test_existing_provider_table_gets_contact_consent_migration(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "yardly-legacy.sqlite3"
            with sqlite3.connect(database_path) as connection:
                connection.execute(
                    """
                    CREATE TABLE providers (
                        id TEXT PRIMARY KEY,
                        business_name TEXT NOT NULL,
                        contact_name TEXT NOT NULL,
                        email TEXT NOT NULL,
                        phone TEXT NOT NULL,
                        description TEXT NOT NULL DEFAULT '',
                        primary_zip_code TEXT NOT NULL,
                        status TEXT NOT NULL DEFAULT 'pending',
                        created_at TEXT NOT NULL
                    )
                    """
                )
            initialize_database(database_path)
            with sqlite3.connect(database_path) as connection:
                columns = {
                    row[1] for row in connection.execute("PRAGMA table_info(providers)")
                }
            self.assertIn("contact_consent_at", columns)

    def test_pending_provider_is_not_publicly_discoverable(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "yardly-test.sqlite3"
            save_provider_application(
                "provider-pending",
                "Green Lawn Co",
                "Alex Green",
                "alex@example.com",
                "555-555-0100",
                "Lawn mowing and edging.",
                "60540",
                ["lawn-care"],
                "2026-12-24T12:00:00+00:00",
                database_path,
            )
            self.assertEqual(list_providers("lawn-care", "60540", database_path), [])

    def test_provider_matches_any_approved_service_area_zip(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "yardly-test.sqlite3"
            save_provider_application(
                "provider-multi-area",
                "Green Lawn Co",
                "Alex Green",
                "alex@example.com",
                "555-555-0100",
                "Serving nearby communities.",
                "60540",
                ["lawn-care"],
                "2026-12-24T12:00:00+00:00",
                database_path,
                service_area_zip_codes=["60564", "60565"],
            )
            with sqlite3.connect(database_path) as connection:
                connection.execute(
                    "UPDATE providers SET status = 'approved' WHERE id = ?",
                    ("provider-multi-area",),
                )
            self.assertEqual(len(list_providers("lawn-care", "60540", database_path)), 1)
            self.assertEqual(len(list_providers("lawn-care", "60564", database_path)), 1)
            self.assertEqual(len(list_providers("lawn-care", "60565", database_path)), 1)
            self.assertEqual(list_providers("lawn-care", "60566", database_path), [])

    def test_provider_not_accepting_new_work_is_hidden_from_search(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "yardly-test.sqlite3"
            save_provider_application(
                "provider-unavailable", "Green Lawn Co", "Alex Green",
                "alex@example.com", "555-555-0100", "", "60540",
                ["lawn-care"], "2026-12-24T12:00:00+00:00", database_path,
            )
            with sqlite3.connect(database_path) as connection:
                connection.execute(
                    "UPDATE providers SET status='approved', accepting_new_work=0 WHERE id=?",
                    ("provider-unavailable",),
                )
            self.assertEqual(list_providers("lawn-care", "60540", database_path), [])

    def test_public_profile_returns_only_approved_provider_details(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "yardly-test.sqlite3"
            save_provider_application(
                "provider-public-profile",
                "Green Lawn Co",
                "Alex Green",
                "alex@example.com",
                "555-555-0100",
                "Lawn mowing and edging.",
                "60540",
                ["lawn-care", "yard-cleanup"],
                "2026-12-24T12:00:00+00:00",
                database_path,
                service_area_zip_codes=["60564"],
            )
            self.assertIsNone(get_public_provider_profile("provider-public-profile", database_path))
            with sqlite3.connect(database_path) as connection:
                connection.execute(
                    "UPDATE providers SET status = 'approved' WHERE id = ?",
                    ("provider-public-profile",),
                )
            profile = get_public_provider_profile("provider-public-profile", database_path)
            self.assertEqual(profile["business_name"], "Green Lawn Co")
            self.assertEqual(profile["service_area_zip_codes"], ["60540", "60564"])
            self.assertEqual(profile["services"], ["Lawn care", "Yard cleanup"])
            self.assertNotIn("email", profile)
            self.assertNotIn("phone", profile)
            self.assertNotIn("contact_name", profile)

    def test_provider_access_tokens_are_one_time_display_and_revocable(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "yardly-test.sqlite3"
            save_provider_application(
                "provider-token", "Green Lawn Co", "Alex Green", "alex@example.com",
                "555-555-0100", "", "60540", ["lawn-care"],
                "2026-12-24T12:00:00+00:00", database_path,
            )
            self.assertIsNone(issue_provider_access_token("provider-token", "now", database_path))
            with sqlite3.connect(database_path) as connection:
                connection.execute("UPDATE providers SET status='approved' WHERE id='provider-token'")
            token = issue_provider_access_token("provider-token", "now", database_path)
            self.assertTrue(token)
            self.assertEqual(get_provider_id_for_access_token(token, database_path), "provider-token")
            self.assertEqual(revoke_provider_access_tokens("provider-token", "later", database_path), 1)
            self.assertIsNone(get_provider_id_for_access_token(token, database_path))

    def test_provider_can_update_public_profile_services_and_availability(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "yardly-test.sqlite3"
            save_provider_application(
                "provider-edit", "Green Lawn Co", "Alex Green", "alex@example.com",
                "555-555-0100", "Old description", "60540", ["lawn-care"],
                "2026-12-24T12:00:00+00:00", database_path,
            )
            with sqlite3.connect(database_path) as connection:
                connection.execute("UPDATE providers SET status='approved' WHERE id='provider-edit'")
            changed = update_provider_profile(
                "provider-edit", "Green Lawn & Garden", "Updated intro", "60564",
                ["60565"], ["landscaping", "yard-cleanup"], "Weekdays, 8 AM–5 PM", False,
                database_path,
            )
            self.assertTrue(changed)
            profile = get_public_provider_profile("provider-edit", database_path)
            self.assertEqual(profile["business_name"], "Green Lawn & Garden")
            self.assertEqual(profile["primary_zip_code"], "60564")
            self.assertEqual(profile["service_area_zip_codes"], ["60564", "60565"])
            self.assertEqual(profile["services"], ["Landscaping", "Yard cleanup"])
            self.assertEqual(profile["availability_note"], "Weekdays, 8 AM–5 PM")
            self.assertEqual(profile["accepting_new_work"], 0)

    def test_pending_application_lists_all_service_area_zips(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "yardly-test.sqlite3"
            save_provider_application(
                "provider-pending-areas",
                "Green Lawn Co",
                "Alex Green",
                "alex@example.com",
                "555-555-0100",
                "",
                "60540",
                ["lawn-care"],
                "2026-12-24T12:00:00+00:00",
                database_path,
                service_area_zip_codes=["60564", "60565"],
            )
            pending = list_pending_provider_applications(database_path)
            self.assertEqual(
                set(pending[0]["service_area_zip_codes"].split(",")),
                {"60540", "60564", "60565"},
            )

    def test_database_rejects_duplicate_service_area_zips(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "yardly-test.sqlite3"
            with self.assertRaises(ValueError):
                save_provider_application(
                    "provider-duplicate-areas",
                    "Green Lawn Co",
                    "Alex Green",
                    "alex@example.com",
                    "555-555-0100",
                    "",
                    "60540",
                    ["lawn-care"],
                    "2026-12-24T12:00:00+00:00",
                    database_path,
                    service_area_zip_codes=["60540"],
                )
            with sqlite3.connect(database_path) as connection:
                count = connection.execute(
                    "SELECT COUNT(*) FROM providers WHERE id = ?",
                    ("provider-duplicate-areas",),
                ).fetchone()[0]
            self.assertEqual(count, 0)

    def test_staff_review_can_approve_a_pending_provider_once(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "yardly-test.sqlite3"
            save_provider_application(
                "provider-review",
                "Green Lawn Co",
                "Alex Green",
                "alex@example.com",
                "555-555-0100",
                "",
                "60540",
                ["lawn-care"],
                "2026-12-24T12:00:00+00:00",
                database_path,
            )
            pending = list_pending_provider_applications(database_path)
            self.assertEqual(len(pending), 1)
            self.assertEqual(pending[0]["email"], "alex@example.com")
            self.assertTrue(review_provider_application("provider-review", "approved", database_path))
            self.assertFalse(review_provider_application("provider-review", "rejected", database_path))
            self.assertEqual(len(list_providers("lawn-care", "60540", database_path)), 1)

    def test_staff_review_can_reject_without_publishing_provider(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "yardly-test.sqlite3"
            save_provider_application(
                "provider-reject",
                "Green Lawn Co",
                "Alex Green",
                "alex@example.com",
                "555-555-0100",
                "",
                "60540",
                ["lawn-care"],
                "2026-12-24T12:00:00+00:00",
                database_path,
            )
            self.assertTrue(review_provider_application("provider-reject", "rejected", database_path))
            self.assertEqual(list_pending_provider_applications(database_path), [])
            self.assertEqual(list_providers("lawn-care", "60540", database_path), [])

    def test_review_rejects_invalid_decision(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "yardly-test.sqlite3"
            with self.assertRaises(ValueError):
                review_provider_application("provider-1", "published", database_path)

    def test_provider_application_records_contact_consent_timestamp(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "yardly-test.sqlite3"
            save_provider_application(
                "provider-consent",
                "Green Lawn Co",
                "Alex Green",
                "alex@example.com",
                "555-555-0100",
                "",
                "60540",
                ["lawn-care"],
                "2026-12-24T12:00:00+00:00",
                database_path,
            )
            with sqlite3.connect(database_path) as connection:
                row = connection.execute(
                    "SELECT status, contact_consent_at FROM providers WHERE id = ?",
                    ("provider-consent",),
                ).fetchone()
            self.assertEqual(row, ("pending", "2026-12-24T12:00:00+00:00"))

    def test_approved_provider_matches_only_selected_service_and_zip(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "yardly-test.sqlite3"
            save_provider_application(
                "provider-approved",
                "Green Lawn Co",
                "Alex Green",
                "alex@example.com",
                "555-555-0100",
                "Lawn mowing and edging.",
                "60540",
                ["lawn-care", "yard-cleanup"],
                "2026-12-24T12:00:00+00:00",
                database_path,
            )
            with sqlite3.connect(database_path) as connection:
                connection.execute(
                    "UPDATE providers SET status = 'approved' WHERE id = ?",
                    ("provider-approved",),
                )

            results = list_providers("lawn-care", "60540", database_path)
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0]["business_name"], "Green Lawn Co")
            self.assertNotIn("email", results[0])
            self.assertNotIn("phone", results[0])
            self.assertEqual(list_providers("landscaping", "60540", database_path), [])
            self.assertEqual(list_providers("lawn-care", "60541", database_path), [])

    def test_provider_application_rejects_unknown_service_without_saving(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "yardly-test.sqlite3"
            with self.assertRaises(ValueError):
                save_provider_application(
                    "provider-invalid",
                    "Green Lawn Co",
                    "Alex Green",
                    "alex@example.com",
                    "555-555-0100",
                    "",
                    "60540",
                    ["not-a-service"],
                    "2026-12-24T12:00:00+00:00",
                    database_path,
                )
            with sqlite3.connect(database_path) as connection:
                count = connection.execute(
                    "SELECT COUNT(*) FROM providers WHERE id = ?",
                    ("provider-invalid",),
                ).fetchone()[0]
            self.assertEqual(count, 0)

    def test_search_is_saved(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "yardly-test.sqlite3"
            save_search(
                "search-test-1",
                "lawn-care",
                "60540",
                "2026-12-11T12:00:00+00:00",
                database_path,
            )
            with sqlite3.connect(database_path) as connection:
                row = connection.execute(
                    "SELECT service_id, zip_code FROM searches WHERE id = ?",
                    ("search-test-1",),
                ).fetchone()
            self.assertEqual(row, ("lawn-care", "60540"))

    def test_searches_enforce_unique_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "yardly-test.sqlite3"
            save_search(
                "same-id",
                "lawn-care",
                "60540",
                "2026-12-11T12:00:00+00:00",
                database_path,
            )
            with self.assertRaises(sqlite3.IntegrityError):
                save_search(
                    "same-id",
                    "lawn-care",
                    "60541",
                    "2026-12-11T12:01:00+00:00",
                    database_path,
                )


if __name__ == "__main__":
    unittest.main()
