"""Small, thread-affine SQLite connection factory."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from ..core.errors import DatabaseError


def connect(path: str | Path, *, wal: bool = False) -> sqlite3.Connection:
    try:
        connection = sqlite3.connect(str(path))
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        if wal:
            connection.execute("PRAGMA journal_mode = WAL")
        return connection
    except sqlite3.Error as exc:
        raise DatabaseError("Could not open the inspection database.") from exc
