"""Qt-free state models shared by future GUI views and tests."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Page(StrEnum):
    DASHBOARD = "Dashboard"
    IMPORT = "Import"
    METADATA = "Metadata"
    VALIDATION = "Validation"
    IMAGE_PREVIEW = "Image Preview"
    REPORTS = "Reports"
    HISTORY = "History"
    SETTINGS = "Settings"


@dataclass(frozen=True, slots=True)
class AppState:
    page: Page = Page.DASHBOARD
    busy: bool = False
    status: str = "Ready"

    def navigate(self, page: Page) -> AppState:
        return AppState(page=page, busy=self.busy, status=self.status)

    def with_status(self, status: str, *, busy: bool | None = None) -> AppState:
        return AppState(
            page=self.page,
            busy=self.busy if busy is None else busy,
            status=status,
        )
