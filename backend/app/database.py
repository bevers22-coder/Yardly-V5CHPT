"""Small SQLite persistence layer for Yardly's first marketplace workflows."""
from __future__ import annotations

import hashlib
import os
import secrets
import sqlite3
from pathlib import Path
from typing import Any

DEFAULT_DATABASE_PATH = Path(__file__).resolve().parent.parent / "data" / "yardly.sqlite3"
DATABASE_PATH = Path(os.getenv("YARDLY_DATABASE_PATH", str(DEFAULT_DATABASE_PATH)))

SERVICE_SEEDS = (
    ("lawn-care", "Lawn care", "Mowing, edging and recurring upkeep", "✳", "Everyday essential"),
    ("landscaping", "Landscaping", "Planting, mulch and outdoor upgrades", "❋", "Make it yours"),
    ("yard-cleanup", "Yard cleanup", "Leaves, branches and seasonal resets", "▧", "Fresh start"),
    ("snow-removal", "Snow removal", "Driveways, paths and walkways", "❄", "Seasonal help"),
)


def connect(database_path: Path = DATABASE_PATH) -> sqlite3.Connection:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database_path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    return connection


def initialize_database(database_path: Path = DATABASE_PATH) -> None:
    with connect(database_path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS services (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL UNIQUE,
                description TEXT NOT NULL,
                icon TEXT NOT NULL,
                tag TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS searches (
                id TEXT PRIMARY KEY,
                service_id TEXT NOT NULL REFERENCES services(id),
                zip_code TEXT NOT NULL CHECK(length(zip_code) = 5),
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS providers (
                id TEXT PRIMARY KEY,
                business_name TEXT NOT NULL CHECK(length(business_name) BETWEEN 2 AND 100),
                contact_name TEXT NOT NULL CHECK(length(contact_name) BETWEEN 2 AND 100),
                email TEXT NOT NULL CHECK(length(email) <= 254),
                phone TEXT NOT NULL CHECK(length(phone) BETWEEN 7 AND 25),
                description TEXT NOT NULL DEFAULT '' CHECK(length(description) <= 500),
                primary_zip_code TEXT NOT NULL CHECK(length(primary_zip_code) = 5),
                status TEXT NOT NULL DEFAULT 'pending'
                    CHECK(status IN ('pending', 'approved', 'rejected')),
                created_at TEXT NOT NULL,
                contact_consent_at TEXT NOT NULL DEFAULT ''
            )
            """
        )
        provider_columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(providers)").fetchall()
        }
        if "contact_consent_at" not in provider_columns:
            connection.execute(
                "ALTER TABLE providers ADD COLUMN contact_consent_at TEXT NOT NULL DEFAULT ''"
            )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS provider_services (
                provider_id TEXT NOT NULL REFERENCES providers(id) ON DELETE CASCADE,
                service_id TEXT NOT NULL REFERENCES services(id),
                PRIMARY KEY (provider_id, service_id)
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS provider_service_areas (
                provider_id TEXT NOT NULL REFERENCES providers(id) ON DELETE CASCADE,
                zip_code TEXT NOT NULL CHECK(length(zip_code) = 5),
                PRIMARY KEY (provider_id, zip_code)
            )
            """
        )
        provider_profile_columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(providers)").fetchall()
        }
        if "availability_note" not in provider_profile_columns:
            connection.execute(
                "ALTER TABLE providers ADD COLUMN availability_note TEXT NOT NULL DEFAULT ''"
            )
        if "accepting_new_work" not in provider_profile_columns:
            connection.execute(
                "ALTER TABLE providers ADD COLUMN accepting_new_work INTEGER NOT NULL DEFAULT 1"
            )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS provider_access_tokens (
                token_hash TEXT PRIMARY KEY,
                provider_id TEXT NOT NULL REFERENCES providers(id) ON DELETE CASCADE,
                created_at TEXT NOT NULL,
                revoked_at TEXT
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_provider_tokens_provider ON provider_access_tokens(provider_id)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_providers_status ON providers(status)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_provider_areas_zip ON provider_service_areas(zip_code)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_searches_zip_created ON searches(zip_code, created_at)"
        )
        connection.executemany(
            """
            INSERT OR IGNORE INTO services (id, name, description, icon, tag)
            VALUES (?, ?, ?, ?, ?)
            """,
            SERVICE_SEEDS,
        )


def check_database(database_path: Path = DATABASE_PATH) -> dict[str, str]:
    """Verify SQLite can be opened and queried before reporting healthy."""
    with connect(database_path) as connection:
        connection.execute("SELECT 1").fetchone()
        connection.execute("SELECT COUNT(*) FROM services").fetchone()
    return {"status": "connected", "engine": "sqlite"}


def list_services(database_path: Path = DATABASE_PATH) -> list[dict[str, Any]]:
    initialize_database(database_path)
    with connect(database_path) as connection:
        rows = connection.execute(
            """
            SELECT id, name, description, icon, tag
            FROM services WHERE is_active = 1 ORDER BY name
            """
        ).fetchall()
    return [dict(row) for row in rows]


def save_search(
    search_id: str,
    service_id: str,
    zip_code: str,
    created_at: str,
    database_path: Path = DATABASE_PATH,
) -> None:
    initialize_database(database_path)
    with connect(database_path) as connection:
        connection.execute(
            """
            INSERT INTO searches (id, service_id, zip_code, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (search_id, service_id, zip_code, created_at),
        )


def save_provider_application(
    provider_id: str,
    business_name: str,
    contact_name: str,
    email: str,
    phone: str,
    description: str,
    primary_zip_code: str,
    service_ids: list[str],
    created_at: str,
    database_path: Path = DATABASE_PATH,
    service_area_zip_codes: list[str] | None = None,
) -> None:
    """Store a professional application privately until it is approved."""
    initialize_database(database_path)
    with connect(database_path) as connection:
        available_ids = {
            row["id"]
            for row in connection.execute(
                "SELECT id FROM services WHERE is_active = 1"
            ).fetchall()
        }
        unknown_ids = set(service_ids) - available_ids
        if unknown_ids:
            raise ValueError("One or more selected services are unavailable.")

        additional_zips = service_area_zip_codes or []
        all_zips = [primary_zip_code, *additional_zips]
        if (
            len(additional_zips) > 9
            or len(set(all_zips)) != len(all_zips)
            or any(len(zip_code) != 5 or not zip_code.isdigit() for zip_code in all_zips)
        ):
            raise ValueError("Add up to 9 additional, unique five-digit ZIP codes.")

        connection.execute(
            """
            INSERT INTO providers (
                id, business_name, contact_name, email, phone, description,
                primary_zip_code, status, created_at, contact_consent_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)
            """,
            (
                provider_id,
                business_name,
                contact_name,
                email,
                phone,
                description,
                primary_zip_code,
                created_at,
                created_at,
            ),
        )
        connection.executemany(
            "INSERT INTO provider_services (provider_id, service_id) VALUES (?, ?)",
            [(provider_id, service_id) for service_id in service_ids],
        )
        connection.executemany(
            "INSERT INTO provider_service_areas (provider_id, zip_code) VALUES (?, ?)",
            [(provider_id, zip_code) for zip_code in all_zips],
        )


def list_providers(
    service_id: str,
    zip_code: str,
    database_path: Path = DATABASE_PATH,
) -> list[dict[str, Any]]:
    """Return only approved professionals matching both service and ZIP code."""
    initialize_database(database_path)
    with connect(database_path) as connection:
        rows = connection.execute(
            """
            SELECT
                p.id,
                p.business_name,
                p.description,
                p.primary_zip_code,
                GROUP_CONCAT(DISTINCT s.name) AS services
            FROM providers AS p
            INNER JOIN provider_services AS ps ON ps.provider_id = p.id
            INNER JOIN services AS s ON s.id = ps.service_id
            INNER JOIN provider_service_areas AS pa ON pa.provider_id = p.id
            WHERE p.status = 'approved'
              AND p.accepting_new_work = 1
              AND ps.service_id = ?
              AND pa.zip_code = ?
              AND s.is_active = 1
            GROUP BY p.id, p.business_name, p.description, p.primary_zip_code
            ORDER BY p.business_name COLLATE NOCASE
            """,
            (service_id, zip_code),
        ).fetchall()
    return [dict(row) for row in rows]


def get_public_provider_profile(
    provider_id: str,
    database_path: Path = DATABASE_PATH,
) -> dict[str, Any] | None:
    """Return approved profile details only; never expose private contact fields."""
    initialize_database(database_path)
    with connect(database_path) as connection:
        provider = connection.execute(
            """
            SELECT id, business_name, description, primary_zip_code,
                   availability_note, accepting_new_work
            FROM providers
            WHERE id = ? AND status = 'approved'
            """,
            (provider_id,),
        ).fetchone()
        if provider is None:
            return None
        services = connection.execute(
            """
            SELECT s.name
            FROM provider_services AS ps
            INNER JOIN services AS s ON s.id = ps.service_id
            WHERE ps.provider_id = ? AND s.is_active = 1
            ORDER BY s.name COLLATE NOCASE
            """,
            (provider_id,),
        ).fetchall()
        areas = connection.execute(
            """
            SELECT zip_code
            FROM provider_service_areas
            WHERE provider_id = ?
            ORDER BY zip_code
            """,
            (provider_id,),
        ).fetchall()
    return {
        **dict(provider),
        "services": [row["name"] for row in services],
        "service_area_zip_codes": [row["zip_code"] for row in areas],
    }


def issue_provider_access_token(
    provider_id: str,
    created_at: str,
    database_path: Path = DATABASE_PATH,
) -> str | None:
    """Create a one-time display access token for an approved professional."""
    initialize_database(database_path)
    with connect(database_path) as connection:
        approved = connection.execute(
            "SELECT 1 FROM providers WHERE id = ? AND status = 'approved'",
            (provider_id,),
        ).fetchone()
        if approved is None:
            return None
        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        connection.execute(
            """
            INSERT INTO provider_access_tokens (token_hash, provider_id, created_at)
            VALUES (?, ?, ?)
            """,
            (token_hash, provider_id, created_at),
        )
    return token


def revoke_provider_access_tokens(
    provider_id: str,
    revoked_at: str,
    database_path: Path = DATABASE_PATH,
) -> int:
    initialize_database(database_path)
    with connect(database_path) as connection:
        cursor = connection.execute(
            """
            UPDATE provider_access_tokens
            SET revoked_at = ?
            WHERE provider_id = ? AND revoked_at IS NULL
            """,
            (revoked_at, provider_id),
        )
    return cursor.rowcount


def get_provider_id_for_access_token(
    token: str,
    database_path: Path = DATABASE_PATH,
) -> str | None:
    initialize_database(database_path)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    with connect(database_path) as connection:
        row = connection.execute(
            """
            SELECT t.provider_id
            FROM provider_access_tokens AS t
            INNER JOIN providers AS p ON p.id = t.provider_id
            WHERE t.token_hash = ? AND t.revoked_at IS NULL AND p.status = 'approved'
            """,
            (token_hash,),
        ).fetchone()
    return row["provider_id"] if row else None


def update_provider_profile(
    provider_id: str,
    business_name: str,
    description: str,
    primary_zip_code: str,
    additional_zip_codes: list[str],
    service_ids: list[str],
    availability_note: str,
    accepting_new_work: bool,
    database_path: Path = DATABASE_PATH,
) -> bool:
    """Update editable public fields for an approved professional only."""
    initialize_database(database_path)
    all_zips = [primary_zip_code, *additional_zip_codes]
    if (
        len(additional_zip_codes) > 9
        or len(set(all_zips)) != len(all_zips)
        or any(len(zip_code) != 5 or not zip_code.isdigit() for zip_code in all_zips)
    ):
        raise ValueError("Use one primary and up to 9 additional unique five-digit ZIP codes.")
    with connect(database_path) as connection:
        approved = connection.execute(
            "SELECT 1 FROM providers WHERE id = ? AND status = 'approved'",
            (provider_id,),
        ).fetchone()
        if approved is None:
            return False
        available_ids = {
            row["id"]
            for row in connection.execute(
                "SELECT id FROM services WHERE is_active = 1"
            ).fetchall()
        }
        if not service_ids or len(set(service_ids)) != len(service_ids) or not set(service_ids).issubset(available_ids):
            raise ValueError("Choose one or more available services without duplicates.")
        connection.execute(
            """
            UPDATE providers
            SET business_name = ?, description = ?, primary_zip_code = ?,
                availability_note = ?, accepting_new_work = ?
            WHERE id = ? AND status = 'approved'
            """,
            (business_name, description, primary_zip_code, availability_note, int(accepting_new_work), provider_id),
        )
        connection.execute("DELETE FROM provider_services WHERE provider_id = ?", (provider_id,))
        connection.executemany(
            "INSERT INTO provider_services (provider_id, service_id) VALUES (?, ?)",
            [(provider_id, service_id) for service_id in service_ids],
        )
        connection.execute("DELETE FROM provider_service_areas WHERE provider_id = ?", (provider_id,))
        connection.executemany(
            "INSERT INTO provider_service_areas (provider_id, zip_code) VALUES (?, ?)",
            [(provider_id, zip_code) for zip_code in all_zips],
        )
    return True


def list_pending_provider_applications(
    database_path: Path = DATABASE_PATH,
) -> list[dict[str, Any]]:
    """Return private application details for trusted, local staff review only."""
    initialize_database(database_path)
    with connect(database_path) as connection:
        rows = connection.execute(
            """
            SELECT
                p.id,
                p.business_name,
                p.contact_name,
                p.email,
                p.phone,
                p.description,
                p.primary_zip_code,
                GROUP_CONCAT(DISTINCT pa.zip_code) AS service_area_zip_codes,
                p.created_at,
                p.contact_consent_at,
                GROUP_CONCAT(DISTINCT s.name) AS services
            FROM providers AS p
            LEFT JOIN provider_services AS ps ON ps.provider_id = p.id
            LEFT JOIN services AS s ON s.id = ps.service_id
            LEFT JOIN provider_service_areas AS pa ON pa.provider_id = p.id
            WHERE p.status = 'pending'
            GROUP BY p.id
            ORDER BY p.created_at ASC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def review_provider_application(
    provider_id: str,
    decision: str,
    database_path: Path = DATABASE_PATH,
) -> bool:
    """Approve or reject one pending application; never overwrite a prior decision."""
    if decision not in {"approved", "rejected"}:
        raise ValueError("Decision must be 'approved' or 'rejected'.")
    initialize_database(database_path)
    with connect(database_path) as connection:
        cursor = connection.execute(
            """
            UPDATE providers
            SET status = ?
            WHERE id = ? AND status = 'pending'
            """,
            (decision, provider_id),
        )
    return cursor.rowcount == 1
