"""Small SQLite persistence layer for Yardly's first marketplace workflows."""
from __future__ import annotations

import os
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
        connection.execute("""
            CREATE TABLE IF NOT EXISTS professionals (
                id TEXT PRIMARY KEY,
                contact_name TEXT NOT NULL,
                business_name TEXT NOT NULL,
                email TEXT NOT NULL,
                service_id TEXT NOT NULL REFERENCES services(id),
                zip_code TEXT NOT NULL CHECK(length(zip_code) = 5),
                description TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                UNIQUE(email, service_id, zip_code)
            )
        """)
        connection.execute("CREATE INDEX IF NOT EXISTS idx_professionals_service_zip ON professionals(service_id, zip_code)")
        # Additive migration keeps existing local preview databases compatible.
        search_columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(searches)").fetchall()
        }
        if "project_details" not in search_columns:
            connection.execute("ALTER TABLE searches ADD COLUMN project_details TEXT NOT NULL DEFAULT ''")
        if "timeframe" not in search_columns:
            connection.execute("ALTER TABLE searches ADD COLUMN timeframe TEXT NOT NULL DEFAULT 'flexible'")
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
    project_details: str = "",
    timeframe: str = "flexible",
) -> None:
    initialize_database(database_path)
    with connect(database_path) as connection:
        connection.execute(
            """
            INSERT INTO searches (id, service_id, zip_code, created_at, project_details, timeframe)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (search_id, service_id, zip_code, created_at, project_details, timeframe),
        )


def create_professional(
    professional_id: str, contact_name: str, business_name: str, email: str,
    service_id: str, zip_code: str, description: str, created_at: str,
    database_path: Path = DATABASE_PATH,
) -> None:
    initialize_database(database_path)
    with connect(database_path) as connection:
        connection.execute(
            """INSERT INTO professionals
            (id, contact_name, business_name, email, service_id, zip_code, description, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (professional_id, contact_name, business_name, email.lower(), service_id, zip_code, description, created_at),
        )


def find_professionals(
    service_id: str, zip_code: str, database_path: Path = DATABASE_PATH
) -> list[dict[str, Any]]:
    initialize_database(database_path)
    with connect(database_path) as connection:
        rows = connection.execute(
            """SELECT id, business_name, service_id, zip_code, description, created_at
            FROM professionals WHERE service_id = ? AND zip_code = ?
            ORDER BY created_at DESC LIMIT 20""",
            (service_id, zip_code),
        ).fetchall()
    return [dict(row) for row in rows]
