import unittest
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError

from app.main import SearchCreate, create_search, get_services


class ApiTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
