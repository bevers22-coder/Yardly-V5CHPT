import sqlite3
import tempfile
import unittest
from pathlib import Path

from app.database import check_database, list_services, save_search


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
