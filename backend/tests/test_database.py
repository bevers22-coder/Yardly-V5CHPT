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

    def test_search_project_details_and_timeframe_are_saved(self):
        import sqlite3

        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "yardly-test.sqlite3"
            save_search(
                "search-details-1",
                "lawn-care",
                "60540",
                "2026-12-17T12:00:00+00:00",
                database_path,
                project_details="Mow and edge the front lawn.",
                timeframe="next-week",
            )
            with sqlite3.connect(database_path) as connection:
                row = connection.execute(
                    "SELECT project_details, timeframe FROM searches WHERE id = ?",
                    ("search-details-1",),
                ).fetchone()
            self.assertEqual(row, ("Mow and edge the front lawn.", "next-week"))

    def test_search_is_saved(self):
        import sqlite3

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


if __name__ == "__main__":
    unittest.main()
