"""Current SQLite schema."""

from __future__ import annotations

SCHEMA_VERSION = 1


def create_schema(connection: object) -> None:
    connection.executescript(  # type: ignore[attr-defined]
        """
        CREATE TABLE IF NOT EXISTS inspections (
            id TEXT PRIMARY KEY, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS imported_files (
            id INTEGER PRIMARY KEY,
            inspection_id TEXT NOT NULL REFERENCES inspections(id),
            sha256 TEXT NOT NULL, size INTEGER NOT NULL, status TEXT NOT NULL,
            UNIQUE(inspection_id, sha256)
        );
        CREATE TABLE IF NOT EXISTS findings (
            id INTEGER PRIMARY KEY,
            inspection_id TEXT NOT NULL REFERENCES inspections(id),
            rule_id TEXT NOT NULL, severity TEXT NOT NULL, message TEXT NOT NULL,
            tag TEXT
        );
        CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        PRAGMA user_version = 1;
        """
    )
