"""Parameterised persistence operations."""

from __future__ import annotations

import sqlite3
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from ..core.errors import DatabaseError
from .schema import SCHEMA_VERSION, create_schema


@dataclass(frozen=True, slots=True)
class Inspection:
    id: str
    created_at: str


class Repository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        try:
            current = int(connection.execute("PRAGMA user_version").fetchone()[0])
            if current > SCHEMA_VERSION:
                raise DatabaseError("The database was created by a newer application.")
            create_schema(connection)
            connection.commit()
        except sqlite3.Error as exc:
            raise DatabaseError(
                "Could not initialise the inspection database."
            ) from exc

    def create_inspection(self) -> Inspection:
        item = Inspection(uuid.uuid4().hex, datetime.now(UTC).isoformat())
        try:
            self.connection.execute(
                "INSERT INTO inspections VALUES (?, ?)", (item.id, item.created_at)
            )
            self.connection.commit()
            return item
        except sqlite3.Error as exc:
            raise DatabaseError("Could not create an inspection.") from exc

    def add_file(self, inspection_id: str, sha256: str, size: int, status: str) -> None:
        try:
            self.connection.execute(
                "INSERT INTO imported_files (inspection_id, sha256, size, status) "
                "VALUES (?, ?, ?, ?)",
                (inspection_id, sha256, size, status),
            )
            self.connection.commit()
        except sqlite3.Error as exc:
            raise DatabaseError("Could not store the imported file record.") from exc

    def add_finding(
        self,
        inspection_id: str,
        rule_id: str,
        severity: str,
        message: str,
        tag: str | None = None,
    ) -> None:
        try:
            self.connection.execute(
                "INSERT INTO findings (inspection_id, rule_id, severity, message, tag) "
                "VALUES (?, ?, ?, ?, ?)",
                (inspection_id, rule_id, severity, message, tag),
            )
            self.connection.commit()
        except sqlite3.Error as exc:
            raise DatabaseError("Could not store the validation finding.") from exc

    def findings(self, inspection_id: str) -> list[sqlite3.Row]:
        return list(
            self.connection.execute(
                "SELECT rule_id, severity, message, tag FROM findings "
                "WHERE inspection_id = ? ORDER BY rule_id, id",
                (inspection_id,),
            )
        )

    def set_setting(self, key: str, value: str) -> None:
        self.connection.execute(
            "INSERT INTO settings(key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )
        self.connection.commit()

    def get_setting(self, key: str) -> str | None:
        row = self.connection.execute(
            "SELECT value FROM settings WHERE key = ?", (key,)
        ).fetchone()
        return None if row is None else str(row[0])
