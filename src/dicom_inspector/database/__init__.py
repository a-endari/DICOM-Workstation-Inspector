"""SQLite persistence for inspection history."""

from .connection import connect
from .repository import Repository

__all__ = ["Repository", "connect"]
